@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"

set "PY_CMD=%LISTENING_PYTHON%"
if not defined PY_CMD if exist "%~dp0.venv\Scripts\python.exe" set "PY_CMD=%~dp0.venv\Scripts\python.exe"
if not defined PY_CMD set "PY_CMD=python"

set "PYW_CMD="
if exist "%~dp0.venv\Scripts\pythonw.exe" set "PYW_CMD=%~dp0.venv\Scripts\pythonw.exe"
if not defined PYW_CMD (
    where pythonw >nul 2>nul
    if not errorlevel 1 (
        set "PYW_CMD=pythonw"
    ) else (
        set "PYW_CMD=%PY_CMD%"
    )
)

if "%~1"=="" (
    start "" "%PYW_CMD%" "%~dp0server.py" --open --reuse --auto-exit
    exit /b 0
)

"%PY_CMD%" "%~dp0server.py" %*
if errorlevel 1 (
    echo.
    echo Failed to start server. Check Python environment or port 8765.
    pause
)
