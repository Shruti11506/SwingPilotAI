@echo off
REM Starts the SwingPilot AI backend on http://127.0.0.1:8000
cd /d "%~dp0backend"
if not exist .venv\Scripts\activate.bat (
  echo The virtual environment is missing. Run SETUP.cmd first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
echo Starting FastAPI on http://127.0.0.1:8000  (Ctrl+C to stop)
echo API docs: http://127.0.0.1:8000/docs
uvicorn app.main:app --reload
pause
