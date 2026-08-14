# 📳 Vibration Meter

**Video-based vibration measurement — mm/s RMS, ISO 10816 compliant**

---

## Quick Start

```bash
# 1. Setup environment
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. Generate ArUco markers (for camera compensation)
python generate_markers.py

# 3. Run the app
streamlit run gui\app.py
```

Open **http://localhost:8501** in your browser.

---

## How It Works

```
Camera/Video → ArUco Compensate (remove shake) → LK Optical Flow (track features)
→ PCA Projection (dominant direction) → Bandpass Filter → FFT Derivative
→ Velocity (mm/s RMS) → ISO 10816 Zone (A/B/C/D)
```

| Step | Technology |
|---|---|
| Camera compensation | ArUco marker tracking |
| Motion estimation | Lucas-Kanade optical flow (sub-pixel) |
| Velocity | Band-limited FFT differentiator |
| Standards | ISO 10816 vibration severity zones |

---

## GUI Pages

| Page | Function |
|---|---|
| **Analyze** | Upload video → draw ROI → measure vibration in mm/s |
| **Live** | Webcam → record → analyze |
| **Calibration** | Compute pixel-to-mm scale factor |

---

## Online Demo

### Option A: Streamlit Cloud (free, permanent)

```bash
# Push to GitHub, then:
# 1. Open https://share.streamlit.io
# 2. New app → select repo → main file: gui/app.py
# 3. Deploy → gets URL like: https://your-app.streamlit.app
```

Run `.\deploy.ps1` for automated setup.

### Option B: ngrok (instant, temporary)

```bash
# Terminal 1:
streamlit run gui\app.py

# Terminal 2:
ngrok http 8501
# → Copy the public URL (e.g., https://abc123.ngrok.io)
```

Run `demo.bat` for one-click demo.

---

## Calibration

To get mm/s, you need the pixel-to-mm scale factor:

1. Place an object of known size in the video frame (ruler, bolt, sticker)
2. Open **Calibration** page in the app
3. Upload a frame → measure the object in pixels
4. Enter the known length in mm → get `scale_mm_per_px`
5. Use that value in Analyze or Live page

---

## ArUco Marker Setup (Camera Compensation)

1. Run `python generate_markers.py` to generate markers in `aruco_markers/`
2. Print marker ID 0 at 100% scale
3. Stick the marker on a **non-vibrating surface** near the machine, visible to the camera
4. Enable ArUco compensation in the GUI or config.yaml

---

## Configuration

Edit `config.yaml` for defaults:

```yaml
scale_mm_per_px: 0.1       # pixel to mm conversion
aruco:
  enabled: true             # camera shake compensation
  dictionary: 4X4_50        # marker dictionary
bandpass:
  low_hz: 1.0               # min vibration frequency
  high_hz: 15.0             # max (must be < fps/2)
iso_zones_mm_s:             # ISO 10816 thresholds
  A: 1.8   B: 4.5   C: 11.2
```

---

## Limitations

- **Nyquist**: 30 fps camera measures up to ~15 Hz only (machines >900 RPM need high-speed camera)
- **Texture required**: Machine surface must have visible texture/features for tracking
- **ArUco visibility**: Marker must be clearly visible for camera compensation

---

## Run Tests

```bash
pytest tests/test_pipeline.py -v
```

All tests verify accuracy < 5% on synthetic sinusoidal motion.

---

## Tech Stack

- Python 3.10+
- OpenCV 5 (optical flow, ArUco)
- NumPy + SciPy (DSP, filtering)
- Streamlit (web GUI)
- Plotly (interactive charts)
