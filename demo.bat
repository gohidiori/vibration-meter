@echo off
echo.
echo ============================================
echo   Vibration Meter - LIVE DEMO via ngrok
echo ============================================
echo.

:: Start Streamlit di window baru
echo [1/2] Starting Streamlit server...
start "Vibration Meter - Streamlit" cmd /c ".venv\Scripts\streamlit.exe run gui\app.py --server.port 8501"
timeout /t 5 /nobreak >nul

:: Start ngrok tunnel
echo [2/2] Starting ngrok tunnel...
echo.
echo ============================================
echo   PUBLIC DEMO URL:
echo ============================================
ngrok http 8501 --log=stdout 2>&1 | findstr "url="
pause
