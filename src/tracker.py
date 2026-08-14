"""
Lucas-Kanade feature tracker anchored to a reference frame.

Tracks Shi-Tomasi corner features from the reference frame to subsequent frames
using pyramid LK optical flow. This avoids drift accumulation from frame-to-frame
integration. Aggregates feature displacements via median and projects onto the
dominant vibration axis (PCA) for robust 1D displacement measurement.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Tuple
import cv2
import numpy as np
from .config import TrackerConfig


def crop_roi(frame: np.ndarray, roi: Tuple[int, int, int, int]) -> np.ndarray:
    x, y, w, h = roi
    return frame[y:y + h, x:x + w].copy()


@dataclass
class TrackingResult:
    displacement_x: np.ndarray
    displacement_y: np.ndarray
    displacement_proj: np.ndarray
    principal_axis: np.ndarray
    n_features: np.ndarray
    time: np.ndarray


class LucasKanadeTracker:
    def __init__(self, roi: Tuple[int, int, int, int], config: TrackerConfig):
        self.roi = roi
        self.config = config
        self.ref_gray: Optional[np.ndarray] = None
        self.ref_features: Optional[np.ndarray] = None
        self.ref_positions: Optional[np.ndarray] = None
        self._frame_count: int = 0
        self._lk_params = dict(
            winSize=(config.window_size, config.window_size),
            maxLevel=config.max_level,
            criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.001),
            minEigThreshold=1e-4,
        )

    def set_reference(self, frame: np.ndarray) -> int:
        roi_rgb = crop_roi(frame, self.roi)
        self.ref_gray = cv2.cvtColor(roi_rgb, cv2.COLOR_BGR2GRAY)
        self.ref_features = self._detect_features(self.ref_gray)
        self.ref_positions = self.ref_features.reshape(-1, 2).astype(np.float32)
        self._frame_count = 0
        return len(self.ref_positions)

    def _detect_features(self, gray: np.ndarray) -> np.ndarray:
        features = cv2.goodFeaturesToTrack(
            gray,
            maxCorners=self.config.max_features,
            qualityLevel=self.config.quality_level,
            minDistance=self.config.min_distance,
            blockSize=7,
        )
        if features is None or len(features) == 0:
            return np.empty((0, 1, 2), dtype=np.float32)

        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.01)
        cv2.cornerSubPix(gray, features, (5, 5), (-1, -1), criteria)
        return features

    def track(self, frame: np.ndarray) -> Tuple[Optional[np.ndarray], int]:
        if self.ref_gray is None or self.ref_features is None or len(self.ref_features) == 0:
            return None, 0

        roi_rgb = crop_roi(frame, self.roi)
        current_gray = cv2.cvtColor(roi_rgb, cv2.COLOR_BGR2GRAY)

        next_features, status, _err = cv2.calcOpticalFlowPyrLK(
            self.ref_gray, current_gray,
            self.ref_features, None,
            **self._lk_params,
        )

        if next_features is None or status is None:
            return None, 0

        status = status.ravel()
        good_mask = status == 1

        if not np.any(good_mask):
            return None, 0

        ref_pos = self.ref_positions[good_mask]
        cur_pos = next_features[good_mask].reshape(-1, 2)

        displacement = cur_pos - ref_pos
        n_valid = len(displacement)

        self._frame_count += 1

        return displacement, n_valid

    def process(self, frames: list[np.ndarray], fps: float) -> TrackingResult:
        n = len(frames)
        disp_x = np.zeros(n)
        disp_y = np.zeros(n)
        n_features = np.zeros(n, dtype=int)

        self.set_reference(frames[0])

        for i in range(n):
            disp, nf = self.track(frames[i])
            if disp is not None and len(disp) > 0:
                median_disp = np.median(disp, axis=0)
                disp_x[i] = median_disp[0]
                disp_y[i] = median_disp[1]
            else:
                disp_x[i] = np.nan
                disp_y[i] = np.nan
            n_features[i] = nf

        mask = ~np.isnan(disp_x)
        if not np.any(mask):
            disp_proj = disp_x.copy()
            principal_axis = np.array([1.0, 0.0])
        else:
            data = np.column_stack([disp_x[mask], disp_y[mask]])
            data_centered = data - np.mean(data, axis=0)
            cov = np.cov(data_centered.T)
            eigenvalues, eigenvectors = np.linalg.eigh(cov)
            principal_axis = eigenvectors[:, -1]
            projected = data @ principal_axis

            disp_proj = np.full(n, np.nan)
            disp_proj[mask] = projected

        t = np.arange(n) / fps

        return TrackingResult(
            displacement_x=disp_x,
            displacement_y=disp_y,
            displacement_proj=disp_proj,
            principal_axis=principal_axis,
            n_features=n_features,
            time=t,
        )
