@echo off
REM Re-runs every check. Safe to run while the servers are up.
setlocal
cd /d "%~dp0"
set LOG=%~dp0verify-log.txt
set FAILED=0
echo SwingPilot AI verification > "%LOG%"
echo %DATE% %TIME% >> "%LOG%"

echo.
echo  Re-running all checks. Output goes to verify-log.txt
echo.

echo [1/5] Backend tests...
echo ===== PYTEST ===== >> "%LOG%"
call backend\.venv\Scripts\python.exe -m pytest backend\tests -q >> "%LOG%" 2>&1
if errorlevel 1 (echo       FAILED & set FAILED=1) else (echo       OK)

echo [2/5] Database and config pre-flight...
echo ===== PREFLIGHT ===== >> "%LOG%"
call backend\.venv\Scripts\python.exe scripts\verify_setup.py >> "%LOG%" 2>&1
if errorlevel 1 (echo       FAILED & set FAILED=1) else (echo       OK)

cd frontend
echo [3/5] Type check...
echo ===== TYPECHECK ===== >> "%LOG%"
call npm run typecheck >> "%LOG%" 2>&1
if errorlevel 1 (echo       FAILED & set FAILED=1) else (echo       OK)

echo [4/5] Frontend tests...
echo ===== VITEST ===== >> "%LOG%"
call npm run test >> "%LOG%" 2>&1
if errorlevel 1 (echo       FAILED & set FAILED=1) else (echo       OK)

echo [5/5] Production build...
echo ===== BUILD ===== >> "%LOG%"
call npm run build >> "%LOG%" 2>&1
if errorlevel 1 (echo       FAILED & set FAILED=1) else (echo       OK)
cd ..

echo.
if "%FAILED%"=="1" (echo  Some checks FAILED - see verify-log.txt) else (echo  All checks passed.)
echo.
pause
endlocal
