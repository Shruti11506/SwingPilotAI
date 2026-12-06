@echo off
title SwingPilot DEBUG Backend
cd /d "C:\Users\Shruti Daware\Desktop\SwingPilotAI\backend"
call .venv\Scripts\activate.bat
echo Starting backend (no reload, logging to backend_debug.log)...
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > "C:\Users\Shruti Daware\Desktop\SwingPilotAI\backend_debug.log" 2>&1
echo Backend exited. Check backend_debug.log for errors.
pause
