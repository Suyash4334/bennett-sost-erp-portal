@echo off
SETLOCAL EnableDelayedExpansion
cd /d "%~dp0"

echo ==========================================================
echo  Starting Bennett University - College ERP Portal (Windows)
echo ==========================================================

REM 1. Setup Backend Python Virtual Environment if missing or copied from Linux/Mac
cd /d "%~dp0backend"
if not exist "venv\Scripts\python.exe" (
    echo [Setup] Creating Python virtual environment for Windows...
    if exist "venv" rmdir /s /q "venv"
    python -m venv venv
    call venv\Scripts\pip.exe install --upgrade pip
    call venv\Scripts\pip.exe install -r requirements.txt
) else (
    venv\Scripts\python.exe -c "import fastapi, uvicorn, sqlalchemy, alembic, openpyxl" >nul 2>&1
    if errorlevel 1 (
        echo [Setup] Installing backend Python dependencies...
        call venv\Scripts\pip.exe install -r requirements.txt
    )
)

echo [1/2] Starting FastAPI Backend on http://localhost:8000 ...
start "Bennett ERP Backend (Port 8000)" cmd /k "cd /d "%~dp0backend" && venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

REM Wait up to 20 seconds for backend health endpoint to respond
echo Waiting for backend API (http://127.0.0.1:8000/api/health) to become ready...
for /L %%i in (1,1,20) do (
    venv\Scripts\python.exe -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=1)" >nul 2>&1
    if not errorlevel 1 (
        echo [OK] FastAPI Backend is live on http://127.0.0.1:8000
        goto :backend_ready
    )
    timeout /t 1 /nobreak >nul
)
echo [WARNING] Backend did not respond within 20s. Check the "Bennett ERP Backend (Port 8000)" window for errors.
:backend_ready

REM 2. Setup Frontend Node modules if missing or copied from Linux/Mac
cd /d "%~dp0frontend"
if not exist "node_modules\.bin\vite.cmd" (
    echo [Setup] Installing frontend npm packages for Windows...
    if exist "node_modules" rmdir /s /q "node_modules"
    call npm install
)

echo [2/2] Starting React+Vite Frontend on http://localhost:5173 ...
echo.
echo Open http://localhost:5173 or http://localhost:8000 in your browser!
call npm run dev -- --host 0.0.0.0 --port 5173
