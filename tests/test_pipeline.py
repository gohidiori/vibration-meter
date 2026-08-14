"""
Integration test: verify pipeline accuracy on synthetic video with known sinusoidal motion.

The test generates a textured patch moving sinusoidally at a known frequency and
amplitude, processes it through the full pipeline (ArUco + tracker + velocity),
and asserts that the measured RMS velocity is within 5% of the theoretical value.
"""

from pathlib import Path
import pytest
from src.config import Config, BandpassConfig
from src.pipeline import VibrationPipeline
from src.synth import generate_synthetic_video


def assert_accuracy(
    measured_rms: float,
    theoretical_rms: float,
    tolerance_pct: float = 5.0,
):
    error_pct = abs(measured_rms - theoretical_rms) / theoretical_rms * 100.0
    assert error_pct < tolerance_pct, (
        f"Accuracy {error_pct:.1f}% exceeds {tolerance_pct}% tolerance. "
        f"Measured: {measured_rms:.3f}, Expected: {theoretical_rms:.3f} mm/s RMS"
    )


class TestPipelineAccuracy:

    @pytest.fixture
    def default_config(self) -> Config:
        return Config(
            scale_mm_per_px=0.1,
            fps=30.0,
            roi=(250, 200, 140, 80),
            bandpass=BandpassConfig(
                low_hz=2.0,
                high_hz=14.0,
                order=4,
            ),
        )

    def test_synthetic_5hz_2mm(self, default_config: Config, tmp_path: Path):
        video_path = tmp_path / "synthetic.mp4"
        path, theoretical_rms = generate_synthetic_video(
            output_path=str(video_path),
            amplitude_mm=2.0,
            frequency_hz=5.0,
            fps=30,
            duration_s=4.0,
            scale_mm_per_px=0.1,
            frame_size=(640, 480),
            texture_size=80,
        )

        assert Path(path).exists(), "Synthetic video was not created"

        pipeline = VibrationPipeline(default_config)
        result = pipeline.analyze_video(str(video_path))

        assert result.velocity_rms_mm_s > 0, "RMS velocity is zero"
        assert result.dominant_freq_hz > 0, "Dominant frequency is zero"

        assert_accuracy(
            result.velocity_rms_mm_s,
            theoretical_rms,
            tolerance_pct=5.0,
        )

    def test_synthetic_3hz_2mm(self, default_config: Config, tmp_path: Path):
        video_path = tmp_path / "synthetic_3hz.mp4"
        path, theoretical_rms = generate_synthetic_video(
            output_path=str(video_path),
            amplitude_mm=2.0,
            frequency_hz=3.0,
            fps=30,
            duration_s=4.0,
            scale_mm_per_px=0.1,
            frame_size=(640, 480),
            texture_size=80,
        )

        pipeline = VibrationPipeline(default_config)
        result = pipeline.analyze_video(str(video_path))

        assert result.dominant_freq_hz > 2.0, f"Expected ~3 Hz, got {result.dominant_freq_hz:.1f}"

        assert_accuracy(
            result.velocity_rms_mm_s,
            theoretical_rms,
            tolerance_pct=5.0,
        )

    def test_tracking_quality_good(self, default_config: Config, tmp_path: Path):
        video_path = tmp_path / "synthetic_quality.mp4"
        path, _ = generate_synthetic_video(
            output_path=str(video_path),
            amplitude_mm=2.0,
            frequency_hz=5.0,
            fps=30,
            duration_s=2.0,
            scale_mm_per_px=0.1,
            frame_size=(640, 480),
            texture_size=80,
        )

        pipeline = VibrationPipeline(default_config)
        result = pipeline.analyze_video(str(video_path))

        assert result.tracking_quality_pct > 80.0, (
            f"Tracking quality {result.tracking_quality_pct:.1f}% below 80%"
        )

    def test_iso_zone_classification(self, default_config: Config, tmp_path: Path):
        video_path = tmp_path / "synthetic_iso.mp4"
        path, _ = generate_synthetic_video(
            output_path=str(video_path),
            amplitude_mm=2.0,
            frequency_hz=5.0,
            fps=30,
            duration_s=2.0,
            scale_mm_per_px=0.1,
            frame_size=(640, 480),
            texture_size=80,
        )

        pipeline = VibrationPipeline(default_config)
        result = pipeline.analyze_video(str(video_path))

        assert result.iso_zone.value in ("A", "B", "C", "D"), (
            f"Invalid ISO zone: {result.iso_zone}"
        )
        assert len(result.iso_zone_label) > 0, "ISO zone label is empty"
