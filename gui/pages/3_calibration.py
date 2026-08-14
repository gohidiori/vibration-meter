"""
Page 3: Calibration — Calculate the pixel-to-mm scale factor
"""

from __future__ import annotations
import sys
from pathlib import Path
import streamlit as st
import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

st.set_page_config(page_title="Calibration — Vibration Meter", page_icon="📐", layout="wide")
st.title("📐 Calibration Setup")

st.markdown("""
### Kalibrasi Skala: Piksel ke Milimeter

Untuk mengukur getaran dalam **mm/s**, Anda harus mengonversi perpindahan **piksel** ke **milimeter**.

**Metode:**
1. Ambil gambar frame dari video yang berisi objek dengan ukuran fisik yang diketahui
2. Gambar garis di sepanjang objek tersebut
3. Masukkan panjang sebenarnya dalam mm
4. Aplikasi akan menghitung `scale_mm_per_px = panjang_mm / panjang_px`

**Contoh objek kalibrasi:**
- Baut M10 (diameter 10 mm)
- Stiker reflektif 50 mm
- Penggaris
- ArUco marker (sudah diketahui ukurannya)
""")

st.markdown("---")

calib_file = st.file_uploader(
    "Upload calibration image",
    type=["png", "jpg", "jpeg", "bmp"],
    key="calib_upload",
)

col_manual, col_auto = st.columns(2)

if calib_file is not None:
    file_bytes = np.asarray(bytearray(calib_file.read()), dtype=np.uint8)
    img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)

    if img is not None:
        st.image(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), caption="Calibration Image", use_container_width=True)

        known_mm = st.number_input(
            "Known length in mm",
            min_value=0.1,
            value=50.0,
            step=0.1,
            help="Panjang objek referensi yang diketahui (dalam mm)",
        )

        col_px, col_calc = st.columns(2)

        with col_px:
            known_px = st.number_input(
                "Measured length in pixels",
                min_value=1,
                value=100,
                step=1,
                help="Panjang objek yang sama, diukur dalam piksel dari gambar",
            )

        if known_px > 0:
            scale = known_mm / known_px
            st.metric("Scale (mm/pixel)", f"{scale:.6f}")

            st.info(
                f"Masukkan nilai **{scale:.6f}** ke kolom 'Scale (mm/pixel)' "
                "di halaman Analyze atau Live."
            )

            st.code(f"scale_mm_per_px: {scale:.6f}", language="yaml")

st.markdown("---")

with col_manual:
    st.markdown("### Kalkulator Skala Manual")
    manual_mm = st.number_input("Known length (mm)", 0.1, 10000.0, 50.0, 0.1, key="man_mm")
    manual_px = st.number_input("Measured length (px)", 1, 10000, 500, 1, key="man_px")

    if manual_px > 0:
        manual_scale = manual_mm / manual_px
        st.metric("Calculated Scale", f"{manual_scale:.6f} mm/px")
        st.code(f"scale_mm_per_px: {manual_scale:.6f}", language="yaml")

with col_auto:
    st.markdown("### Template Kalibrasi Cepat")
    st.markdown("""
    **Jika menggunakan ArUco marker:**
    - Pilih dictionary yang sesuai di config.yaml
    - Ukur sisi fisik marker (dalam mm)
    - Set `marker_size_mm` di config.yaml
    
    **Panduan ukuran umum:**
    | Objek | mm | piksel (pada 640px) |
    |---|---|---|
    | Baut M8 | 8 mm | ~40 px |
    | Baut M12 | 12 mm | ~60 px |
    | Kunci 10mm | 10 mm | ~50 px |
    | Penggaris 50mm | 50 mm | ~250 px |
    """)
