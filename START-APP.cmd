@echo off
REM ===================================================================
REM  Starts everything and opens the app. This is the only file you
REM  need for day-to-day use.
REM ===================================================================
cd /d "%~dp0"

echo.
echo  Starting SwingPilot AI...
echo.

echo  [1/3] Database...
call docker compose up -d db >nul 2>&1
if errorlevel 1 (
  echo        Could not start the database.
  echo        Open Docker Desktop, wait for "Engine running", then run this again.
  echo.
  pause
  exit /b 1
)
echo        running on port 5433

echo  [2/3] Backend...
start "SwingPilot backend" "%~dp0RUN-BACKEND.cmd"
echo        starting on port 8000

echo  [3/3] Frontend...
start "SwingPilot frontend" "%~dp0RUN-FRONTEND.cmd"
echo        starting on port 5173

echo.
echo  Waiting 12 seconds for both servers to come up...
timeout /t 12 /nobreak >nul

echo  Opening http://localhost:5173
start "" "http://localhost:5173"

echo.
echo  ===================================================================
echo   Two black windows are now running the app. KEEP THEM OPEN.
echo   Closing them stops the app and the page goes blank.
echo.
echo   To stop everything later: close both windows, then run
echo   "docker compose down" if you also want to stop the database.
echo  ===================================================================
echo.
pause
