@echo off
REM Starts PostgreSQL 16 in Docker on host port 5433
cd /d "%~dp0"
echo Starting the swingpilot-db container...
call docker compose up -d db
if errorlevel 1 (
  echo.
  echo Failed. Open Docker Desktop and wait until it says "Engine running", then retry.
  pause
  exit /b 1
)
echo.
call docker compose ps
echo.
pause
