"""
Pipeline: orchestrates capture → ArUco → tracker → velocity → metrics.
Supports offline (full video) and live (sliding window) analysis.
"""

from __future__ import annotations
from collections import deque
from dataclasses import dataclass
from typing import Iterator, Optional, Tuple
import time as time_module
import cv2
import numpy as np
from .config import Config
from .capture import VideoSource, VideoFrame
from .aruco import ArucoCompensator
from .tracker import LucasKanadeTracker, crop_roi
from .velocity import (
    compute_velocity_offline,
    compute_velocity_live,
    compute_rms_velocity,
    compute_peak_velocity,
    compute_dominant_frequency,
)
from .metrics import MeasurementResult, ISOZone, classify_iso_zone, ZONE_LABELS


class VibrationPipeline:
    def __init__(self, config: Config):
        config.validate()
        self.config = config
        self.aruco = ArucoCompensator(config.aruco)

    def analyze_video(
        self, source, roi: Optional[Tuple[int, int, int, int]] = None
    ) -> MeasurementResult:
        roi = roi or self.config.roi
        if roi is None:
            raise ValueError("ROI must be specified")

        with VideoSource(source, fps_override=self.config.fps) as vs:
            fps = vs.fps
            frames = []
            first_frame = None

            while True:
                vf = vs.read_frame()
                if vf is None:
                    break
                frames.append(vf.frame)
                if first_frame is None:
                    first_frame = vf.frame

            if len(frames) == 0:
                raise RuntimeError("No frames read from video")

            if self.config.aruco.enabled:
                self.aruco.set_reference(first_frame, n_samples=10)

            tracker = LucasKanadeTracker(roi, self.config.tracker)
            tracing_result = tracker.process(frames, fps)

            raw_disp_x = tracing_result.displacement_x.copy()
            raw_disp_y = tracing_result.displacement_y.copy()
            valid_mask = ~np.isnan(raw_disp_x)

            if np.sum(valid_mask) < 5:
                raise RuntimeError(
                    "Too few valid tracking frames. Check ROI, lighting, and texture."
                )

            comp_x = raw_disp_x.copy()
            comp_y = raw_disp_y.copy()

            for i in range(len(frames)):
                if valid_mask[i] and self.config.aruco.enabled:
                    cres = self.aruco.compensate(frames[i])
                    if cres.valid:
                        comp_x[i] -= cres.dx
                        comp_y[i] -= cres.dy

            comp_data = np.column_stack([
                comp_x[valid_mask], comp_y[valid_mask]
            ])
            comp_centered = comp_data - np.mean(comp_data, axis=0)
            cov = np.cov(comp_centered.T)
            eigenvalues, eigenvectors = np.linalg.eigh(cov)
            principal_axis = eigenvectors[:, -1]
            projected = comp_data @ principal_axis

            disp_proj = np.full(len(frames), np.nan)
            disp_proj[valid_mask] = projected

            vel_result = compute_velocity_offline(
                disp_proj,
                fps,
                self.config.scale_mm_per_px,
                self.config.bandpass,
            )

            iso_zone = classify_iso_zone(
                vel_result.velocity_rms_mm_s, self.config.iso_zones_mm_s
            )

            tracking_quality = (
                100.0 * np.sum(valid_mask) / len(valid_mask)
                if len(valid_mask) > 0
                else 0.0
            )

            return MeasurementResult(
                time=vel_result.time,
                displacement_x_px=comp_x,
                displacement_y_px=comp_y,
                displacement_mm=vel_result.displacement_mm,
                velocity_mm_s=vel_result.velocity_mm_s,
                velocity_rms_mm_s=vel_result.velocity_rms_mm_s,
                velocity_peak_mm_s=vel_result.velocity_peak_mm_s,
                dominant_freq_hz=vel_result.dominant_freq_hz,
                iso_zone=iso_zone,
                iso_zone_label=ZONE_LABELS[iso_zone],
                freq_hz=vel_result.freq_hz,
                spectrum=vel_result.spectrum,
                principal_axis=principal_axis,
                n_features=tracing_result.n_features,
                n_valid_frames=int(np.sum(valid_mask)),
                roi=roi,
                scale_mm_per_px=self.config.scale_mm_per_px,
                fps=fps,
                tracking_quality_pct=tracking_quality,
            )

    def live_generator(
        self,
        camera_id: int = 0,
        roi: Optional[Tuple[int, int, int, int]] = None,
    ) -> Iterator[dict]:
        roi = roi or self.config.roi
        if roi is None:
            raise ValueError("ROI must be specified")

        cap = cv2.VideoCapture(camera_id)
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open camera {camera_id}")

        fps_nominal = cap.get(cv2.CAP_PROP_FPS)
        if fps_nominal <= 0:
            fps_nominal = 30.0
        if self.config.fps > 0:
            fps_nominal = self.config.fps

        window_samples = max(
            30,
            int(self.config.processing.spectrum_window_s * fps_nominal),
        )

        disp_buf = deque(maxlen=window_samples)
        vel_buf = deque(maxlen=window_samples)
        time_buf = deque(maxlen=window_samples)
        ref_set = False
        tracker = None

        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break

                t_now = time_module.time()
                is_bgr = len(frame.shape) == 3

                if not ref_set:
                    if self.config.aruco.enabled:
                        ref_set = self.aruco.set_reference(frame, n_samples=5)
                    else:
                        ref_set = True
                    if ref_set:
                        tracker = LucasKanadeTracker(roi, self.config.tracker)
                        tracker.set_reference(frame)
                    continue

                if tracker is None:
                    continue

                disp, nf = tracker.track(frame)
                if disp is None:
                    continue

                comp = self.aruco.compensate(frame)

                median_disp = np.median(disp, axis=0) if len(disp) > 0 else np.array([0.0, 0.0])
                if comp.valid:
                    median_disp[0] -= comp.dx
                    median_disp[1] -= comp.dy

                disp_val = np.linalg.norm(median_disp)
                time_buf.append(t_now)
                disp_buf.append(disp_val)

                if len(disp_buf) >= 10:
                    d_arr = np.array(disp_buf)
                    v_arr = compute_velocity_live(
                        d_arr, fps_nominal,
                        self.config.scale_mm_per_px,
                        self.config.processing,
                    )
                    vel_buf.append(float(np.mean(np.abs(v_arr))))

                velocity_rms = 0.0
                velocity_peak = 0.0
                dominant_freq = 0.0
                iso_zone = ISOZone.A

                if len(disp_buf) >= window_samples // 2:
                    d_full = np.array(disp_buf)
                    try:
                        vr = compute_velocity_offline(
                            d_full, fps_nominal,
                            self.config.scale_mm_per_px,
                            self.config.bandpass,
                        )
                        velocity_rms = vr.velocity_rms_mm_s
                        velocity_peak = vr.velocity_peak_mm_s
                        dominant_freq = vr.dominant_freq_hz
                        iso_zone = classify_iso_zone(velocity_rms, self.config.iso_zones_mm_s)
                    except Exception:
                        pass

                annotated = frame.copy()
                if is_bgr:
                    x, y, w, h = roi
                    cv2.rectangle(annotated, (x, y), (x + w, y + h), (0, 255, 0), 2)
                    cv2.putText(
                        annotated,
                        f"RMS: {velocity_rms:.2f} mm/s | {iso_zone.value}",
                        (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 255, 0),
                        2,
                    )

                yield {
                    "frame": annotated,
                    "velocity_rms_mm_s": velocity_rms,
                    "velocity_peak_mm_s": velocity_peak,
                    "dominant_freq_hz": dominant_freq,
                    "iso_zone": iso_zone,
                    "iso_zone_label": ZONE_LABELS[iso_zone],
                    "n_features_tracked": nf,
                    "tracking_quality_pct": 100.0 * nf / self.config.tracker.max_features,
                    "aruco_valid": comp.valid,
                    "timestamp": t_now,
                }

        finally:
            cap.release()
