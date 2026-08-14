"""
Vibration Meter — Video-based vibration measurement in mm/s (ISO 10816)
"""

import streamlit as st

st.set_page_config(
    page_title="Vibration Meter",
    page_icon="📳",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("📳 Vibration Meter")
st.markdown("**Video-based vibration measurement — ISO 10816 compliant**")
st.markdown("---")
st.markdown("""
### Cara Menggunakan:
1. **Analyze** — Upload video, pilih ROI, analisis getaran dalam mm/s
2. **Live** — Monitoring getaran real-time dari webcam
3. **Calibration** — Kalibrasi skala piksel ke mm
""")

st.info("Pilih halaman dari sidebar di kiri.")
