"""
Synthetic video generator for pipeline validation.

Generates a video of a textured patch moving with known sinusoidal motion,
plus an ArUco marker at a static position. This allows testing the full
measurement pipeline with a known ground truth.
"""

from __future__ import annotations
import tempfile
from pathlib import Path
from typing import Tuple
import cv2
import numpy as np


def _generate_textured_patch(
    size: int = 80,
    texture_size: int = 4,
    seed: int = 42,
) -> np.ndarray:
    rng = np.random.RandomState(seed)
    patch = rng.randint(40, 220, (texture_size, texture_size), dtype=np.uint8)
    patch = cv2.resize(patch, (size, size), interpolation=cv2.INTER_NEAREST)
    return cv2.cvtColor(patch, cv2.COLOR_GRAY2BGR)


def generate_synthetic_video(
    output_path: str | Path,
    amplitude_mm: float = 2.0,
    frequency_hz: float = 5.0,
    fps: int = 30,
    duration_s: float = 4.0,
    scale_mm_per_px: float = 0.1,
    frame_size: Tuple[int, int] = (640, 480),
    texture_size: int = 80,
    aruco_dict_name: str = "DICT_4X4_50",
) -> Tuple[str, float]:
    if hasattr(cv2.aruco, aruco_dict_name):
        aruco_dict = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, aruco_dict_name))
    else:
        aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    marker_img = cv2.aruco.generateImageMarker(aruco_dict, 0, 60)
    if len(marker_img.shape) == 2:
        marker_img = cv2.cvtColor(marker_img, cv2.COLOR_GRAY2BGR)

    amplitude_px = amplitude_mm / scale_mm_per_px
    fundamental = amplitude_px * np.sin(2.0 * np.pi * frequency_hz * 0.0)

    patch = _generate_textured_patch(size=texture_size)

    cx_static = frame_size[0] // 2
    cy_static = frame_size[1] // 2
    marker_x = 20
    marker_y = 20

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(str(output_path), fourcc, fps, frame_size)

    theoretical_rms_mm_s = amplitude_mm * (2.0 * np.pi * frequency_hz) / np.sqrt(2.0)

    n_frames = int(duration_s * fps)
    for i in range(n_frames):
        t = i / fps
        disp_px = amplitude_px * np.sin(2.0 * np.pi * frequency_hz * t)

        frame = np.ones((frame_size[1], frame_size[0], 3), dtype=np.uint8) * 128

        cx = cx_static + int(disp_px)
        cy = cy_static

        x1 = cx - texture_size // 2
        y1 = cy - texture_size // 2
        x2 = x1 + texture_size
        y2 = y1 + texture_size

        frame[y1:y2, x1:x2] = patch

        frame[marker_y:marker_y + 60, marker_x:marker_x + 60] = marker_img

        out.write(frame)

    out.release()

    return str(output_path), theoretical_rms_mm_s


def generate_synthetic_in_memory(
    amplitude_mm: float = 2.0,
    frequency_hz: float = 5.0,
    fps: int = 30,
    duration_s: float = 4.0,
    scale_mm_per_px: float = 0.1,
    frame_size: Tuple[int, int] = (640, 480),
    texture_size: int = 80,
    aruco_dict_name: str = "DICT_4X4_50",
) -> Tuple[list, float, float]:
    if hasattr(cv2.aruco, aruco_dict_name):
        aruco_dict = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, aruco_dict_name))
    else:
        aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    marker_img = cv2.aruco.generateImageMarker(aruco_dict, 0, 60)
    if len(marker_img.shape) == 2:
        marker_img = cv2.cvtColor(marker_img, cv2.COLOR_GRAY2BGR)

    amplitude_px = amplitude_mm / scale_mm_per_px

    patch = _generate_textured_patch(size=texture_size)

    cx_static = frame_size[0] // 2
    cy_static = frame_size[1] // 2
    marker_x = 20
    marker_y = 20

    theoretical_rms_mm_s = amplitude_mm * (2.0 * np.pi * frequency_hz) / np.sqrt(2.0)

    n_frames = int(duration_s * fps)
    frames = []
    for i in range(n_frames):
        t = i / fps
        disp_px = amplitude_px * np.sin(2.0 * np.pi * frequency_hz * t)

        frame = np.ones((frame_size[1], frame_size[0], 3), dtype=np.uint8) * 128

        cx = cx_static + int(disp_px)
        cy = cy_static

        x1 = cx - texture_size // 2
        y1 = cy - texture_size // 2
        x2 = x1 + texture_size
        y2 = y1 + texture_size

        frame[y1:y2, x1:x2] = patch

        frame[marker_y:marker_y + 60, marker_x:marker_x + 60] = marker_img

        frames.append(frame)

    return frames, theoretical_rms_mm_s, fps
