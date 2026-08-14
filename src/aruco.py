"""
ArUco marker detection and camera shake compensation.

Uses ArUco markers to detect and subtract global camera motion,
isolating the vibration signal from camera shake.

Limitation: compensates translation only (not rotation). Sufficient for small camera shake.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Tuple
import logging
import cv2
import numpy as np
from .config import ArucoConfig

logger = logging.getLogger(__name__)


@dataclass
class ArucoDetection:
    marker_id: int
    center: Tuple[float, float]
    corners: np.ndarray
    rotation: float


@dataclass
class CompensationResult:
    dx: float
    dy: float
    valid: bool


class ArucoCompensator:
    def __init__(self, config: ArucoConfig):
        self.config = config
        self.enabled = config.enabled
        self.reference_center: Optional[Tuple[float, float]] = None
        self.reference_rotation: Optional[float] = None
        self._ref_buf: list = []

        dict_name = f"DICT_{config.dictionary}"
        if hasattr(cv2.aruco, dict_name):
            dictionary = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, dict_name))
        else:
            logger.warning(
                "Unknown ArUco dictionary '%s', falling back to DICT_4X4_50", config.dictionary
            )
            dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)

        params = cv2.aruco.DetectorParameters()
        self.detector = cv2.aruco.ArucoDetector(dictionary, params)
        self._marker_image_size = 200

    def detect(self, frame: np.ndarray) -> Optional[ArucoDetection]:
        gray = frame if len(frame.shape) == 2 else cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _rejected = self.detector.detectMarkers(gray)

        if ids is None or len(ids) == 0:
            return None

        if self.config.marker_id is not None:
            flat_ids = ids.ravel()
            mask = flat_ids == self.config.marker_id
            if not np.any(mask):
                return None
            idx = int(np.where(mask)[0][0])
            marker_id = self.config.marker_id
        else:
            idx = 0
            marker_id = int(ids.ravel()[0])
        c = corners[idx][0]
        center = tuple(np.mean(c, axis=0).astype(float))

        dx = c[1][0] - c[0][0]
        dy = c[1][1] - c[0][1]
        rotation = float(np.arctan2(dy, dx))

        return ArucoDetection(
            marker_id=marker_id,
            center=center,
            corners=c,
            rotation=rotation,
        )

    def set_reference(self, frame: np.ndarray, n_samples: int = 10) -> bool:
        self._ref_buf = []
        for _ in range(n_samples):
            d = self.detect(frame)
            if d is not None:
                self._ref_buf.append(d.center)

        if len(self._ref_buf) < 3:
            logger.warning("ArUco reference: only %d/%d frames had marker", len(self._ref_buf), n_samples)
            if len(self._ref_buf) == 0:
                return False

        self.reference_center = tuple(np.mean(self._ref_buf, axis=0))
        self.reference_rotation = None
        return True

    def compensate(self, frame: np.ndarray) -> CompensationResult:
        if not self.enabled:
            return CompensationResult(dx=0.0, dy=0.0, valid=True)

        if self.reference_center is None:
            return CompensationResult(dx=0.0, dy=0.0, valid=False)

        detection = self.detect(frame)
        if detection is None:
            return CompensationResult(dx=0.0, dy=0.0, valid=False)

        dx = detection.center[0] - self.reference_center[0]
        dy = detection.center[1] - self.reference_center[1]

        return CompensationResult(dx=float(dx), dy=float(dy), valid=True)

    def compensate_points(
        self, points: np.ndarray, result: CompensationResult
    ) -> np.ndarray:
        if not result.valid:
            return points
        compensated = points.copy()
        compensated[:, 0] -= result.dx
        compensated[:, 1] -= result.dy
        return compensated

    def draw_marker(self, size: int = 200) -> np.ndarray:
        dict_name = f"DICT_{self.config.dictionary}"
        if hasattr(cv2.aruco, dict_name):
            dictionary = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, dict_name))
        else:
            dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        marker_id = self.config.marker_id if self.config.marker_id is not None else 0
        return cv2.aruco.generateImageMarker(dictionary, marker_id, size)

    def reset_reference(self) -> None:
        self.reference_center = None
        self.reference_rotation = None
        self._ref_buf.clear()
