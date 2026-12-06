@echo off
setlocal enabledelayedexpansion
title SwingPilot AI — Phase 9 Migration + Restart
cd /d "C:\Users\Shruti Daware\Desktop\SwingPilotAI"

echo ============================================================
echo  SwingPilot AI — Phase 9 Migration + Backend Restart
echo ============================================================
echo.

REM ── 1. Kill existing backend process on port 8000 ───────────
echo [1/4] Stopping existing backend (port 8000)...
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    echo       Killing PID %%p
    taskkill /F /PID %%p >nul 2>&1
)
echo       Done.
echo.

REM ── 2. Run Alembic migration ─────────────────────────────────
echo [2/4] Running: alembic upgrade head
cd /d "C:\Users\Shruti Daware\Desktop\SwingPilotAI\backend"
call .venv\Scripts\activate.bat
alembic upgrade head
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Migration failed. Check output above.
    echo         Is Docker running? Start DB with: docker compose up -d db
    pause
    exit /b 1
)
echo.
echo       Migration complete.
echo.

REM ── 3. Start backend in a new window ────────────────────────
echo [3/4] Starting backend server...
start "SwingPilot Backend" cmd /k "cd /d C:\Users\Shruti Daware\Desktop\SwingPilotAI\backend && call .venv\Scripts\activate.bat && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
echo       Backend starting in new window...
echo.

REM ── 4. Wait and confirm ──────────────────────────────────────
echo [4/4] Waiting 4 seconds for backend to come up...
timeout /t 4 /nobreak >nul
echo.
echo ============================================================
echo  Done! Strategy Lab (Phase 9) is now live.
echo  Refresh your browser at http://localhost:5176/strategy-lab
echo ============================================================
echo.
pause
