@echo off
setlocal
chcp 65001 >nul
title PU-13 - Launcher

cd /d "%~dp0"

set "NO_COLOR=1"
set "FORCE_COLOR=0"
set "TERM=dumb"
set "PYTHONUNBUFFERED=1"
set "PYTHONIOENCODING=utf-8"

cls
echo ==========================================
echo              PU-13
echo       SYSTEM STARTUP
echo ==========================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Python virtual environment not found.
    echo.
    echo Please create it using:
    echo python -m venv .venv
    echo.
    pause
    exit /b 1
)

if not exist "main.py" (
    echo [ERROR] main.py not found.
    echo.
    pause
    exit /b 1
)

echo [OK] Python environment found.
echo [OK] Application files found.
echo.
echo Starting PU-13 server...
echo.
echo API documentation:
echo http://127.0.0.1:8000/docs
echo.
echo Press CTRL+C to stop the server.
echo ==========================================
echo.

start "" /b powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:8000/docs'"

".venv\Scripts\python.exe" -u main.py serve

echo.
echo ==========================================
echo PU-13 server has stopped.
echo ==========================================
echo.

pause
endlocal
