@echo off
REM Starts the SwingPilot AI frontend on http://localhost:5173
cd /d "%~dp0frontend"
if not exist node_modules (
  echo Dependencies are missing. Run SETUP.cmd first.
  pause
  exit /b 1
)
echo Starting Vite on http://localhost:5173  (Ctrl+C to stop)
npm run dev
pause
