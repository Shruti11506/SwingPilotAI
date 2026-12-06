Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "cmd.exe /k ""cd /d C:\Users\Shruti Daware\Desktop\SwingPilotAI\backend && .venv\Scripts\activate && python -B -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload""", 1, False
