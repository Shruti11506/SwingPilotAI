Set oShell = CreateObject("WScript.Shell")
oShell.Run "cmd /c cd /d ""C:\Users\Shruti Daware\Desktop\SwingPilotAI\backend"" && call .venv\Scripts\activate.bat && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log > ""C:\Users\Shruti Daware\Desktop\SwingPilotAI\backend_debug.log"" 2>&1", 0, False
WScript.Sleep 8000
