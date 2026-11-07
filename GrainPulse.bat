@echo off
title GrainPulse v1.0.0 - BSAIPL Production Console
cd /d "%~dp0"

echo ======================================================================
echo   GRAINPULSE v1.0.0: Enterprise Distillery Intelligence Console
echo   Bokaro Spirits & Allied Industries Pvt. Ltd. (BSAIPL)
echo ======================================================================
echo.

if exist "backend\.venv\Scripts\python.exe" (
    echo [INFO] Starting GrainPulse Unified Application Server...
    start "" http://localhost:8000
    "backend\.venv\Scripts\python.exe" backend\run_server.py
) else (
    echo [INFO] Python virtual environment not found. Using system python...
    start "" http://localhost:8000
    python backend\run_server.py
)

pause

