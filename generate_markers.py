"""
ArUco Marker Generator - for printing and calibration.

Usage: python generate_markers.py
Output: aruco_markers/marker_id0.png ... aruco_markers/marker_id9.png
"""

import cv2
import numpy as np
from pathlib import Path

DICT_NAME = "DICT_4X4_50"
MARKER_SIZE_PX = 400
BORDER_PX = 50
MARKER_IDS = list(range(10))

def main():
    output_dir = Path(__file__).resolve().parent / "aruco_markers"
    output_dir.mkdir(exist_ok=True)

    dict_id = getattr(cv2.aruco, DICT_NAME)
    dictionary = cv2.aruco.getPredefinedDictionary(dict_id)

    for marker_id in MARKER_IDS:
        marker = cv2.aruco.generateImageMarker(dictionary, marker_id, MARKER_SIZE_PX)

        img = 255 - marker
        img = np.pad(img, BORDER_PX, mode="constant", constant_values=255)
        img = img.copy()

        font = cv2.FONT_HERSHEY_SIMPLEX
        label = f"DICT_4X4_50 ID:{marker_id}  Size:{MARKER_SIZE_PX}px"
        text_size = cv2.getTextSize(label, font, 0.8, 2)[0]
        cv2.putText(img, label, (img.shape[1] // 2 - text_size[0] // 2, img.shape[0] - 20),
                    font, 1.0, (0, 0, 0), 2, cv2.LINE_8)

        output_path = output_dir / f"marker_id{marker_id}.png"
        cv2.imwrite(str(output_path), img)
        print(f"Generated: {output_path}")

    print(f"\nAll markers saved to: {output_dir}")
    print("Print at 100% scale. Each marker is 400x400 pixels.")
    print("Recommended: stick on non-vibrating surface near the machine.")
    print("Use marker_id=0 (default in config.yaml).")

if __name__ == "__main__":
    main()
