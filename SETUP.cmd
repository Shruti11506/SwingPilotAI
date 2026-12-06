@echo off
REM ===================================================================
REM  SwingPilot AI - Phase 1 setup and verification
REM  Double-click this file. Everything is logged to setup-log.txt.
REM ===================================================================
setlocal
cd /d "%~dp0"
set LOG=%~dp0setup-log.txt
set FAILED=0

echo SwingPilot AI setup > "%LOG%"
echo Started %DATE% %TIME% >> "%LOG%"
echo. >> "%LOG%"

echo ============================================
echo  SwingPilot AI - Phase 1 setup
echo  Full output is being written to setup-log.txt
echo ============================================
echo.

REM ---------- versions -------------------------------------------------
echo [0/9] Recording tool versions...
echo ===== VERSIONS ===== >> "%LOG%"
python --version >> "%LOG%" 2>&1
node --version   >> "%LOG%" 2>&1
call npm --version    >> "%LOG%" 2>&1
call docker --version >> "%LOG%" 2>&1
echo. >> "%LOG%"

REM ---------- database -------------------------------------------------
echo [1/9] Starting PostgreSQL 16 in Docker (port 5433)...
echo ===== DOCKER COMPOSE UP ===== >> "%LOG%"
call docker compose up -d db >> "%LOG%" 2>&1
if errorlevel 1 (
  echo       FAILED - is Docker Desktop running? See setup-log.txt
  echo DOCKER COMPOSE FAILED >> "%LOG%"
  set FAILED=1
) else (
  echo       OK
  call docker compose ps >> "%LOG%" 2>&1
  echo       Waiting 15s for the database to become healthy...
  timeout /t 15 /nobreak >nul
  call docker compose ps >> "%LOG%" 2>&1
)
echo. >> "%LOG%"

REM ---------- backend install ------------------------------------------
echo [2/9] Creating backend virtual environment...
echo ===== VENV ===== >> "%LOG%"
cd backend
if not exist .venv (
  python -m venv .venv >> "%LOG%" 2>&1
  if errorlevel 1 (
    echo       FAILED to create venv. See setup-log.txt
    echo VENV CREATION FAILED >> "%LOG%"
    goto :report
  )
)
echo       OK

echo [3/9] Installing Python dependencies (this takes a few minutes)...
echo ===== PIP INSTALL ===== >> "%LOG%"
call .venv\Scripts\python.exe -m pip install --upgrade pip >> "%LOG%" 2>&1
call .venv\Scripts\python.exe -m pip install -r requirements.txt >> "%LOG%" 2>&1
if errorlevel 1 (
  echo       FAILED - see the PIP INSTALL section of setup-log.txt
  echo PIP INSTALL FAILED >> "%LOG%"
  goto :report
)
echo       OK
echo ===== RESOLVED VERSIONS ===== >> "%LOG%"
call .venv\Scripts\python.exe -m pip freeze > requirements.lock.txt 2>>"%LOG%"
type requirements.lock.txt >> "%LOG%" 2>&1

REM ---------- backend verify ------------------------------------------
echo [4/9] Running backend tests (expect 14 passed)...
echo ===== PYTEST ===== >> "%LOG%"
call .venv\Scripts\python.exe -m pytest >> "%LOG%" 2>&1
if errorlevel 1 (echo       FAILED & set FAILED=1) else (echo       OK)

echo [5/9] Applying database migrations...
echo ===== ALEMBIC UPGRADE HEAD ===== >> "%LOG%"
call .venv\Scripts\python.exe -m alembic upgrade head >> "%LOG%" 2>&1
if errorlevel 1 (echo       FAILED & set FAILED=1) else (echo       OK)
echo ===== ALEMBIC CURRENT ===== >> "%LOG%"
call .venv\Scripts\python.exe -m alembic current >> "%LOG%" 2>&1

echo ===== PREFLIGHT ===== >> "%LOG%"
call .venv\Scripts\python.exe ..\scripts\verify_setup.py >> "%LOG%" 2>&1
cd ..

REM ---------- frontend ------------------------------------------------
echo [6/9] Installing frontend dependencies (several minutes)...
echo ===== NPM INSTALL ===== >> "%LOG%"
cd frontend
call npm install >> "%LOG%" 2>&1
if errorlevel 1 (
  echo       FAILED - see the NPM INSTALL section of setup-log.txt
  echo NPM INSTALL FAILED >> "%LOG%"
  goto :report
)
echo       OK

echo [7/9] Type checking...
echo ===== TYPECHECK ===== >> "%LOG%"
call npm run typecheck >> "%LOG%" 2>&1
if errorlevel 1 (echo       FAILED & set FAILED=1) else (echo       OK)

echo [8/9] Running frontend tests (expect 16 passed)...
echo ===== VITEST ===== >> "%LOG%"
call npm run test >> "%LOG%" 2>&1
if errorlevel 1 (echo       FAILED & set FAILED=1) else (echo       OK)

echo [9/9] Production build...
echo ===== BUILD ===== >> "%LOG%"
call npm run build >> "%LOG%" 2>&1
if errorlevel 1 (echo       FAILED & set FAILED=1) else (echo       OK)
cd ..

REM ---------- launch --------------------------------------------------
echo.
if "%FAILED%"=="1" (
  echo Some checks FAILED. Servers will still start so you can see the state.
) else (
  echo All checks passed.
)
echo Opening two server windows. Keep them open.
REM Separate launcher files avoid nested-quote problems with paths containing spaces.
start "SwingPilot backend" "%~dp0RUN-BACKEND.cmd"
timeout /t 3 /nobreak >nul
start "SwingPilot frontend" "%~dp0RUN-FRONTEND.cmd"
echo.
echo Give the frontend ~10 seconds, then open  http://localhost:5173
echo.

:report
echo. >> "%LOG%"
echo Finished %DATE% %TIME% >> "%LOG%"
echo ====================================================
echo  Done. Send setup-log.txt to Claude if anything failed.
echo  File: %LOG%
echo ====================================================
echo.
pause
endlocal
