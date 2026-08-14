"""
Configuration loader with dataclasses and validation.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Tuple
import yaml


@dataclass
class ArucoConfig:
    enabled: bool = True
    dictionary: str = "4X4_50"
    marker_id: Optional[int] = None
    marker_size_mm: float = 30.0


@dataclass
class BandpassConfig:
    low_hz: float = 1.0
    high_hz: float = 15.0
    order: int = 4


@dataclass
class ISOZonesConfig:
    A: float = 1.8
    B: float = 4.5
    C: float = 11.2


@dataclass
class TrackerConfig:
    max_features: int = 200
    quality_level: float = 0.01
    min_distance: int = 8
    redetect_interval: int = 30
    window_size: int = 21
    max_level: int = 3


@dataclass
class ProcessingConfig:
    savgol_window: int = 15
    savgol_polyorder: int = 3
    rms_window_s: float = 1.0
    spectrum_window_s: float = 4.0
    resample_fps: Optional[float] = None


@dataclass
class OutputConfig:
    save_csv: bool = True
    save_plot: bool = True


@dataclass
class Config:
    scale_mm_per_px: float = 1.0
    fps: float = 0.0
    roi: Optional[Tuple[int, int, int, int]] = None
    aruco: ArucoConfig = field(default_factory=ArucoConfig)
    bandpass: BandpassConfig = field(default_factory=BandpassConfig)
    iso_zones_mm_s: ISOZonesConfig = field(default_factory=ISOZonesConfig)
    tracker: TrackerConfig = field(default_factory=TrackerConfig)
    processing: ProcessingConfig = field(default_factory=ProcessingConfig)
    output: OutputConfig = field(default_factory=OutputConfig)

    @classmethod
    def from_dict(cls, data: dict) -> Config:
        aruco = ArucoConfig(**data.get("aruco", {}))
        bandpass = BandpassConfig(**data.get("bandpass", {}))
        iso_zones = ISOZonesConfig(**data.get("iso_zones_mm_s", {}))
        tracker = TrackerConfig(**data.get("tracker", {}))
        processing = ProcessingConfig(**data.get("processing", {}))
        output = OutputConfig(**data.get("output", {}))

        roi = data.get("roi")
        if roi is not None:
            roi = tuple(roi)

        return cls(
            scale_mm_per_px=data.get("scale_mm_per_px", 1.0),
            fps=data.get("fps", 0.0),
            roi=roi,
            aruco=aruco,
            bandpass=bandpass,
            iso_zones_mm_s=iso_zones,
            tracker=tracker,
            processing=processing,
            output=output,
        )

    @classmethod
    def from_yaml(cls, path: str | Path) -> Config:
        path = Path(path)
        if not path.exists():
            return cls()
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return cls.from_dict(data)

    def validate(self) -> None:
        if self.scale_mm_per_px <= 0:
            raise ValueError("scale_mm_per_px must be positive")
        if self.fps < 0:
            raise ValueError("fps must be non-negative")
        if self.bandpass.low_hz >= self.bandpass.high_hz:
            raise ValueError("bandpass.low_hz must be < bandpass.high_hz")
        if self.tracker.max_features < 1:
            raise ValueError("tracker.max_features must be >= 1")
        if self.roi is not None and len(self.roi) != 4:
            raise ValueError("roi must be [x, y, w, h] or null")
