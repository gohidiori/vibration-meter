"""
Velocity computation from displacement signals.

Handles:
- Pixel to mm conversion
- Detrending (DC + linear)
- Bandpass filtering (Butterworth)
- Band-limited derivative via FFT (offline, high accuracy)
- Savitzky-Golay derivative (live mode, low latency)
- RMS velocity, peak velocity, frequency spectrum
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Tuple
import numpy as np
from scipy import signal
from .config import BandpassConfig, ProcessingConfig


@dataclass
class VelocityResult:
    time: np.ndarray
    displacement_mm: np.ndarray
    velocity_mm_s: np.ndarray
    velocity_rms_mm_s: float
    velocity_peak_mm_s: float
    dominant_freq_hz: float
    freq_hz: np.ndarray
    spectrum: np.ndarray


def _bandpass_coefficients(
    low: float, high: float, fs: float, order: int
) -> Tuple[np.ndarray, np.ndarray]:
    nyq = 0.5 * fs
    low_norm = low / nyq
    high_norm = high / nyq
    if high_norm >= 1.0:
        b, a = signal.butter(order, low_norm, btype="high")
    else:
        b, a = signal.butter(order, [low_norm, high_norm], btype="band")
    return b, a


def compute_velocity_offline(
    displacement_px: np.ndarray,
    fps: float,
    scale_mm_per_px: float,
    bandpass: BandpassConfig,
) -> VelocityResult:
    d = displacement_px.copy()
    mask = ~np.isnan(d)
    valid_t = np.arange(len(d)) / fps

    d[np.isnan(d)] = np.interp(
        np.flatnonzero(np.isnan(d)),
        np.flatnonzero(mask),
        d[mask],
    )

    d_mm = d * scale_mm_per_px

    d_mm = signal.detrend(d_mm, type="linear")
    d_mm -= np.mean(d_mm)

    b, a = _bandpass_coefficients(
        bandpass.low_hz, bandpass.high_hz, fps, bandpass.order
    )
    d_filtered = signal.filtfilt(b, a, d_mm)

    n = len(d_filtered)
    f = np.fft.rfftfreq(n, d=1.0 / fps)

    D = np.fft.rfft(d_filtered)
    V = D * (1j * 2.0 * np.pi * f)

    mask_band = (f >= bandpass.low_hz) & (f <= bandpass.high_hz)
    V[~mask_band] = 0.0

    velocity = np.fft.irfft(V, n=n)

    velocity_rms = float(np.sqrt(np.mean(velocity ** 2)))
    velocity_peak = float(np.max(np.abs(velocity)))

    spectrum = np.abs(V)
    peak_idx = np.argmax(spectrum[mask_band]) if np.any(mask_band) else 0
    dominant_freq = float(f[mask_band][peak_idx]) if np.any(mask_band) else 0.0

    return VelocityResult(
        time=valid_t,
        displacement_mm=d_mm,
        velocity_mm_s=velocity,
        velocity_rms_mm_s=velocity_rms,
        velocity_peak_mm_s=velocity_peak,
        dominant_freq_hz=dominant_freq,
        freq_hz=f,
        spectrum=spectrum,
    )


def compute_velocity_live(
    displacement_px: np.ndarray,
    fps: float,
    scale_mm_per_px: float,
    processing: ProcessingConfig,
) -> np.ndarray:
    d_mm = displacement_px * scale_mm_per_px
    d_mm = signal.detrend(d_mm, type="linear")
    velocity = signal.savgol_filter(
        d_mm,
        window_length=processing.savgol_window,
        polyorder=processing.savgol_polyorder,
        deriv=1,
        delta=1.0 / fps,
    )
    return velocity


def compute_rms_velocity(velocity_mm_s: np.ndarray) -> float:
    return float(np.sqrt(np.mean(velocity_mm_s ** 2)))


def compute_peak_velocity(velocity_mm_s: np.ndarray) -> float:
    return float(np.max(np.abs(velocity_mm_s)))


def compute_dominant_frequency(velocity_mm_s: np.ndarray, fps: float) -> float:
    n = len(velocity_mm_s)
    f = np.fft.rfftfreq(n, d=1.0 / fps)
    spectrum = np.abs(np.fft.rfft(velocity_mm_s))
    peak_idx = np.argmax(spectrum[1:]) + 1
    return float(f[peak_idx])
