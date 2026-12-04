@echo off
setlocal
cd /d "%~dp0" || exit /b 1

where py.exe >nul 2>nul
if not errorlevel 1 (
    py -3 -B "demo\serve.py" --port 0 --open-browser
    if errorlevel 1 pause
    exit /b
)

where python.exe >nul 2>nul
if not errorlevel 1 (
    python -B "demo\serve.py" --port 0 --open-browser
    if errorlevel 1 pause
    exit /b
)

echo Per aprire la demo serve Python 3.8 o successivo.
pause
exit /b 1
