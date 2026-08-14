"""
Page 2: Live - Real-time vibration monitoring from webcam
"""

from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import streamlit as st
import cv2
import time
from collections import deque

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.config import Config, BandpassConfig, ArucoConfig
from src.pipeline import VibrationPipeline
from gui.components import roi_input_section

st.set_page_config(page_title="Live - Vibration Meter", page_icon="📹", layout="wide")
st.title("📹 Live Vibration Monitoring")

st.warning(
    "Live mode menggunakan webcam. Pastikan ArUco marker terpasang di permukaan "
    "statis jika ingin kompensasi kamera. Untuk hasil terbaik, gunakan tripod."
)

camera_id = st.number_input("Camera ID", 0, 10, 0)

cam_preview = st.empty()
ret, first_frame = None, None
cap_test = cv2.VideoCapture(camera_id)
if cap_test.isOpened():
    ret, first_frame = cap_test.read()
cap_test.release()

if ret and first_frame is not None:
    cam_preview.image(cv2.cvtColor(first_frame, cv2.COLOR_BGR2RGB), use_container_width=True)
    if "roi_canvas_image" not in st.session_state or st.button("Set as ROI background"):
        st.session_state["roi_canvas_image"] = first_frame
    roi = roi_input_section("live")
else:
    st.error(f"Cannot open camera {camera_id}")
    roi = None

st.markdown("---")

col_p1, col_p2 = st.columns(2)
with col_p1:
    scale_mm_per_px = st.number_input("Scale (mm/pixel)", 0.001, 100.0, 0.1, 0.001,
                                       key="live_scale")
with col_p2:
    duration_s = st.number_input("Recording duration (s)", 2.0, 60.0, 10.0, 1.0,
                                  key="live_dur")

col_b1, col_b2 = st.columns(2)
with col_b1:
    low_hz = st.number_input("Low-cut (Hz)", 0.1, 100.0, 1.0, 0.1, key="live_low")
with col_b2:
    high_hz = st.number_input("High-cut (Hz)", 0.5, 500.0, 15.0, 0.1, key="live_high")

aruco_enabled = st.checkbox("Enable ArUco compensation", value=True, key="live_aruco")

if st.button("Start Recording and Analyze", type="primary", disabled=(roi is None)):
    with st.spinner(f"Recording for {duration_s} seconds..."):
        cap = cv2.VideoCapture(camera_id)
        if not cap.isOpened():
            st.error("Cannot open camera")
            st.stop()

        fps_nom = cap.get(cv2.CAP_PROP_FPS)
        if fps_nom <= 0:
            fps_nom = 30.0

        n_frames = int(duration_s * fps_nom)
        frames = []
        t_start = time.time()

        progress_bar = st.progress(0)
        status_text = st.empty()

        for i in range(n_frames):
            ret, frame = cap.read()
            if not ret:
                break

            frames.append(frame.copy())

            elapsed = time.time() - t_start
            progress = min(i / n_frames, 1.0)
            progress_bar.progress(progress)
            status_text.text(f"Recording: {i + 1}/{n_frames} frames ({elapsed:.1f}s)")

            remaining = (i + 1) / fps_nom - elapsed
            if remaining > 0:
                time.sleep(min(remaining, 1.0 / fps_nom))

        cap.release()
        progress_bar.progress(1.0)
        status_text.text(f"Recorded {len(frames)} frames in {time.time() - t_start:.1f}s")

    if len(frames) < 5:
        st.error("Not enough frames recorded")
        st.stop()

    actual_fps = len(frames) / (time.time() - t_start) if len(frames) > 1 else fps_nom

    with st.spinner("Analyzing..."):
        temp_video_path = Path(__file__).parent.parent.parent / "temp_live.mp4"
        h_frame, w_frame = frames[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out = cv2.VideoWriter(str(temp_video_path), fourcc, actual_fps, (w_frame, h_frame))
        for f in frames:
            out.write(f)
        out.release()

        config = Config(
            scale_mm_per_px=scale_mm_per_px,
            fps=actual_fps,
            roi=roi,
            bandpass=BandpassConfig(low_hz=low_hz, high_hz=high_hz, order=4),
            aruco=ArucoConfig(enabled=aruco_enabled),
        )

        pipeline = VibrationPipeline(config)

        try:
            result = pipeline.analyze_video(str(temp_video_path))
        except Exception as e:
            st.error(f"Analysis failed: {e}")
            st.stop()

    st.success("Analysis complete!")

    st.markdown("---")
    st.markdown("## 📋 Results")

    col_r1, col_r2, col_r3, col_r4 = st.columns(4)
    zone_colors = {"A": "green", "B": "orange", "C": "red", "D": "darkred"}

    col_r1.metric("Velocity RMS", f"{result.velocity_rms_mm_s:.4f} mm/s")
    col_r2.metric("Velocity Peak", f"{result.velocity_peak_mm_s:.4f} mm/s")
    col_r3.metric("Dominant Freq", f"{result.dominant_freq_hz:.2f} Hz")

    zone = result.iso_zone.value
    color = zone_colors.get(zone, "gray")
    col_r4.markdown(f"### ISO Zone: :{color}[**{zone}**]")
    col_r4.caption(result.iso_zone_label)

    import plotly.graph_objects as go

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=result.time, y=result.velocity_mm_s,
        mode="lines", name="Velocity",
        line=dict(color="#2196F3"),
    ))
    fig.add_hline(
        y=result.velocity_rms_mm_s,
        line_dash="dash", line_color="orange",
        annotation_text=f"RMS = {result.velocity_rms_mm_s:.3f} mm/s",
    )
    fig.update_layout(
        title="Velocity over Time",
        xaxis_title="Time (s)",
        yaxis_title="Velocity (mm/s)",
        height=400,
    )
    st.plotly_chart(fig, use_container_width=True)

    st.json(result.to_summary())

    import tempfile
    if temp_video_path.exists():
        try:
            temp_video_path.unlink()
        except Exception:
            pass
