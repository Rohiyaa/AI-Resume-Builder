@echo off
setlocal enabledelayedexpansion
echo =========================================================
echo CareerForge AI - Resume Builder ^& Job Application Tracker
echo =========================================================

REM 1. Verify Ollama Local Server
curl -s http://localhost:11434/api/tags >nul 2>&1
if %errorlevel% neq 0 (
    echo [WARN] Ollama server not detected on port 11434. Starting local fallback mode or launch 'ollama serve'.
) else (
    echo [OK] Ollama local inference server is online.
)

REM 2. Determine and activate Python virtual environment
cd backend
set "PYTHONPATH=."

if exist ..\.venv\Scripts\activate.bat (
    call ..\.venv\Scripts\activate.bat
) else if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
) else (
    echo [INFO] Creating Python virtual environment...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    pip install -r requirements.txt
)

echo [INFO] Running Automated Verification Test Suite...
pytest tests/test_suite.py
if %errorlevel% neq 0 (
    echo [ERROR] Automated verification tests failed! Halting startup.
    exit /b 1
)
echo [OK] All backend test suites passed.

echo [INFO] Starting Backend Server (FastAPI on Port 8005)...
start "CareerForgeBackend" cmd /k "set PYTHONPATH=. && uvicorn app.main:app --reload --port 8005"
cd ..

REM 3. Start Frontend UI
cd frontend
if not exist node_modules (
    echo [INFO] Installing Frontend npm dependencies...
    call npm install
)
echo [INFO] Starting Frontend Dev Server (Vite on Port 5173)...
start "CareerForgeFrontend" cmd /k "npm run dev"
cd ..

echo =========================================================
echo CareerForge AI is now LIVE!
echo Backend API Docs : http://localhost:8005/docs
echo Frontend Web UI  : http://localhost:5173
echo =========================================================
