"""
Page 1: Analyze — Upload video, select ROI, measure vibration in mm/s
"""

from __future__ import annotations
import sys
from pathlib import Path
import tempfile
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.config import Config, BandpassConfig, ArucoConfig
from src.pipeline import VibrationPipeline
from gui.components import roi_input_section

st.set_page_config(page_title="Analyze — Vibration Meter", page_icon="📊", layout="wide")
st.title("📊 Analyze Vibration")

uploaded_file = st.file_uploader("Upload video file", type=["mp4", "avi", "mov", "mkv", "webm"])

if uploaded_file is not None:
    tfile = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
    tfile.write(uploaded_file.read())
    video_path = tfile.name

    cap = cv2.VideoCapture(video_path)
    detected_fps = cap.get(cv2.CAP_PROP_FPS)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    ret, first_frame = cap.read()
    cap.release()

    if not ret or first_frame is None:
        st.error("Cannot read video file")
        st.stop()

    col_info1, col_info2, col_info3 = st.columns(3)
    col_info1.metric("FPS", f"{detected_fps:.1f}")
    col_info2.metric("Resolution", f"{w} x {h}")
    col_info3.metric("Frames", total_frames)

    st.image(cv2.cvtColor(first_frame, cv2.COLOR_BGR2RGB), caption="Frame 1", use_container_width=True)
    if "roi_canvas_image" not in st.session_state or st.button("Set as ROI canvas background"):
        st.session_state["roi_canvas_image"] = first_frame

    st.markdown("---")
    st.markdown("### Select Region of Interest (ROI)")

    roi = roi_input_section("analyze")

    st.markdown("---")
    st.markdown("### Measurement Parameters")

    col_p1, col_p2 = st.columns(2)
    with col_p1:
        scale_mm_per_px = st.number_input(
            "Scale (mm/pixel)", 0.001, 100.0, 0.1, 0.001,
            help="mm per pixel. Ukur objek known di frame, hitung: mm_known / px_known.",
        )
    with col_p2:
        fps_override = st.number_input(
            "FPS Override", 0.0, 1000.0, float(detected_fps), 0.1,
            help="0 = auto-detect",
        )

    with st.expander("Bandpass Filter Settings"):
        col_b1, col_b2, col_b3 = st.columns(3)
        with col_b1:
            low_hz = st.number_input("Low-cut (Hz)", 0.1, 100.0, 1.0, 0.1)
        with col_b2:
            high_hz = st.number_input("High-cut (Hz)", 0.5, 500.0, min(15.0, detected_fps / 2 - 0.1), 0.1)
        with col_b3:
            bp_order = st.number_input("Filter Order", 1, 8, 4)

    if st.button("🔍 Analyze", type="primary", disabled=(roi is None)):
        with st.spinner("Analyzing vibration..."):
            config = Config(
                scale_mm_per_px=scale_mm_per_px,
                fps=fps_override if fps_override > 0 else detected_fps,
                roi=roi,
                bandpass=BandpassConfig(
                    low_hz=low_hz,
                    high_hz=high_hz,
                    order=bp_order,
                ),
                aruco=ArucoConfig(enabled=False),
            )

            pipeline = VibrationPipeline(config)

            try:
                result = pipeline.analyze_video(str(video_path))
            except Exception as e:
                st.error(f"Analysis failed: {e}")
                st.stop()

        st.success("Analysis complete!")

        st.markdown("---")
        st.markdown("## 📋 Results")

        col_r1, col_r2, col_r3, col_r4 = st.columns(4)
        zone_colors = {"A": "green", "B": "orange", "C": "red", "D": "darkred"}

        col_r1.metric("Velocity RMS", f"{result.velocity_rms_mm_s:.3f} mm/s")
        col_r2.metric("Velocity Peak", f"{result.velocity_peak_mm_s:.3f} mm/s")
        col_r3.metric("Dominant Freq", f"{result.dominant_freq_hz:.2f} Hz")

        zone = result.iso_zone.value
        color = zone_colors.get(zone, "gray")
        col_r4.markdown(
            f"### ISO Zone: :{color}[**{zone}**]\n\n{result.iso_zone_label}"
        )

        col_q1, col_q2 = st.columns(2)
        col_q1.metric("Tracking Quality", f"{result.tracking_quality_pct:.1f}%")
        col_q2.metric("Valid Frames", f"{result.n_valid_frames}")

        st.markdown("---")

        tab1, tab2, tab3 = st.tabs(["Velocity", "Displacement", "Spectrum"])

        with tab1:
            fig_v = go.Figure()
            fig_v.add_trace(go.Scatter(
                x=result.time,
                y=result.velocity_mm_s,
                mode="lines",
                name="Velocity",
                line=dict(color="#2196F3"),
            ))
            fig_v.add_hline(
                y=result.velocity_rms_mm_s,
                line_dash="dash",
                line_color="orange",
                annotation_text=f"RMS = {result.velocity_rms_mm_s:.3f} mm/s",
            )
            fig_v.update_layout(
                title="Velocity over Time",
                xaxis_title="Time (s)",
                yaxis_title="Velocity (mm/s)",
                height=400,
            )
            st.plotly_chart(fig_v, use_container_width=True)

        with tab2:
            fig_d = go.Figure()
            fig_d.add_trace(go.Scatter(
                x=result.time,
                y=result.displacement_mm * 1000,
                mode="lines",
                name="Displacement",
                line=dict(color="#4CAF50"),
            ))
            fig_d.update_layout(
                title="Displacement over Time",
                xaxis_title="Time (s)",
                yaxis_title="Displacement (µm)",
                height=400,
            )
            st.plotly_chart(fig_d, use_container_width=True)

        with tab3:
            fig_s = go.Figure()
            mask = result.freq_hz >= low_hz
            fig_s.add_trace(go.Scatter(
                x=result.freq_hz[mask],
                y=result.spectrum[mask],
                mode="lines",
                name="Spectrum",
                line=dict(color="#9C27B0"),
                fill="tozeroy",
            ))
            peak_idx = np.argmax(result.spectrum[mask])
            peak_freq = result.freq_hz[mask][peak_idx]
            peak_val = result.spectrum[mask][peak_idx]
            fig_s.add_trace(go.Scatter(
                x=[peak_freq],
                y=[peak_val],
                mode="markers+text",
                text=[f"  {peak_freq:.1f} Hz"],
                textposition="top right",
                marker=dict(size=10, color="red"),
                name="Peak",
            ))
            fig_s.update_layout(
                title="Frequency Spectrum",
                xaxis_title="Frequency (Hz)",
                yaxis_title="Magnitude",
                height=400,
            )
            st.plotly_chart(fig_s, use_container_width=True)

        st.markdown("---")
        st.markdown("### Summary")
        st.json(result.to_summary())

        csv = result.to_dataframe().to_csv(index=False)
        st.download_button(
            "📥 Download CSV",
            csv,
            "vibration_results.csv",
            "text/csv",
        )
