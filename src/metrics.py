"""
ISO 10816 vibration severity zones and measurement summary.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Tuple
import numpy as np
from .config import ISOZonesConfig


class ISOZone(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


ZONE_LABELS = {
    ISOZone.A: "Zone A — Good (Baik)",
    ISOZone.B: "Zone B — Acceptable (Cukup)",
    ISOZone.C: "Zone C — Unsatisfactory (Kurang Baik)",
    ISOZone.D: "Zone D — Unacceptable (Tidak Layak)",
}


def classify_iso_zone(velocity_rms_mm_s: float, zones: ISOZonesConfig) -> ISOZone:
    if velocity_rms_mm_s < zones.A:
        return ISOZone.A
    elif velocity_rms_mm_s < zones.B:
        return ISOZone.B
    elif velocity_rms_mm_s < zones.C:
        return ISOZone.C
    else:
        return ISOZone.D


@dataclass
class MeasurementResult:
    time: np.ndarray
    displacement_x_px: np.ndarray
    displacement_y_px: np.ndarray
    displacement_mm: np.ndarray
    velocity_mm_s: np.ndarray
    velocity_rms_mm_s: float
    velocity_peak_mm_s: float
    dominant_freq_hz: float
    iso_zone: ISOZone
    iso_zone_label: str
    freq_hz: np.ndarray
    spectrum: np.ndarray
    principal_axis: np.ndarray
    n_features: np.ndarray
    n_valid_frames: int
    roi: Optional[Tuple[int, int, int, int]] = None
    scale_mm_per_px: float = 1.0
    fps: float = 30.0
    tracking_quality_pct: float = 100.0

    def to_summary(self) -> dict:
        return {
            "velocity_rms_mm_s": round(self.velocity_rms_mm_s, 3),
            "velocity_peak_mm_s": round(self.velocity_peak_mm_s, 3),
            "dominant_freq_hz": round(self.dominant_freq_hz, 2),
            "iso_zone": self.iso_zone.value,
            "iso_zone_label": self.iso_zone_label,
            "tracking_quality_pct": round(self.tracking_quality_pct, 1),
            "n_valid_frames": self.n_valid_frames,
            "principal_axis": [round(v, 4) for v in self.principal_axis],
            "scale_mm_per_px": self.scale_mm_per_px,
        }

    def to_dataframe(self):
        import pandas as pd
        return pd.DataFrame({
            "time_s": self.time,
            "velocity_mm_s": self.velocity_mm_s,
            "displacement_mm": self.displacement_mm,
        })
