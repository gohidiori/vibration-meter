"""
GUI Component: ROI selector menggunakan streamlit-drawable-canvas.
"""

from __future__ import annotations
from typing import Optional, Tuple
import cv2
import numpy as np
from PIL import Image

try:
    from streamlit_drawable_canvas import st_canvas
    HAS_CANVAS = True
except ImportError:
    HAS_CANVAS = False


def roi_input_section(
    key_prefix: str = "",
) -> Optional[Tuple[int, int, int, int]]:
    import streamlit as st

    use_canvas = HAS_CANVAS and st.checkbox(
        "Gunakan canvas gambar (drag-to-select)", value=True if HAS_CANVAS else False,
        key=f"{key_prefix}_use_canvas",
    )

    if use_canvas and "roi_canvas_image" in st.session_state:
        img = st.session_state["roi_canvas_image"]

        canvas_result = st_canvas(
            fill_color="rgba(255, 0, 0, 0.15)",
            stroke_width=2,
            stroke_color="#00FF00",
            background_image=Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)),
            drawing_mode="rect",
            width=min(img.shape[1], 640),
            height=int(min(img.shape[1], 640) * img.shape[0] / img.shape[1]),
            key=f"{key_prefix}_canvas",
        )

        if canvas_result.json_data is not None:
            objects = canvas_result.json_data.get("objects", [])
            for obj in objects:
                if obj.get("type") == "rect":
                    x = int(obj["left"] * img.shape[1] / canvas_result.json_data.get("width", img.shape[1]))
                    y = int(obj["top"] * img.shape[0] / canvas_result.json_data.get("height", img.shape[0]))
                    w = int(obj["width"] * img.shape[1] / canvas_result.json_data.get("width", img.shape[1]))
                    h = int(obj["height"] * img.shape[0] / canvas_result.json_data.get("height", img.shape[0]))
                    st.success(f"ROI: x={x}, y={y}, w={w}, h={h}")
                    return (x, y, w, h)

        return None

    st.markdown("**Masukkan ROI secara manual:**")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        x = st.number_input("X", 0, 2000, 100, key=f"{key_prefix}_x")
    with col2:
        y = st.number_input("Y", 0, 2000, 100, key=f"{key_prefix}_y")
    with col3:
        w = st.number_input("Width", 10, 2000, 200, key=f"{key_prefix}_w")
    with col4:
        h = st.number_input("Height", 10, 2000, 200, key=f"{key_prefix}_h")

    if w > 0 and h > 0:
        return (x, y, w, h)
    return None
