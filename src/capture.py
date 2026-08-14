"""
Video source abstraction: webcam or file.
"""

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional, Union
import cv2
import numpy as np


@dataclass
class VideoFrame:
    frame: np.ndarray
    timestamp: float
    frame_index: int


class VideoSource:
    def __init__(self, source: Union[int, str, Path], fps_override: float = 0.0):
        self.source = source
        self.cap = cv2.VideoCapture(source)
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot open video source: {source}")

        detected_fps = self.cap.get(cv2.CAP_PROP_FPS)
        self._fps = fps_override if fps_override > 0 else detected_fps
        if self._fps <= 0:
            self._fps = 30.0

        self._width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self._height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self._total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))

    @property
    def fps(self) -> float:
        return self._fps

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    @property
    def total_frames(self) -> int:
        return self._total_frames

    @property
    def duration(self) -> float:
        if self._total_frames > 0:
            return self._total_frames / self._fps
        return 0.0

    def read_frame(self) -> Optional[VideoFrame]:
        ret, frame = self.cap.read()
        if not ret or frame is None:
            return None
        frame_index = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES)) - 1
        timestamp = frame_index / self._fps
        return VideoFrame(frame=frame, timestamp=timestamp, frame_index=frame_index)

    def read_all(self) -> list[VideoFrame]:
        frames = []
        while True:
            vf = self.read_frame()
            if vf is None:
                break
            frames.append(vf)
        return frames

    def iter_frames(self) -> Iterator[VideoFrame]:
        while True:
            vf = self.read_frame()
            if vf is None:
                break
            yield vf

    def reset(self) -> None:
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    def release(self) -> None:
        self.cap.release()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()

    def __del__(self):
        if hasattr(self, "cap") and self.cap is not None:
            self.cap.release()
