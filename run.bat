@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found at .venv\Scripts\python.exe.
    echo Please run setup.bat first to initialize the environment.
    pause
    exit /b 1
)

echo Starting NIGHTWIRE OMEGA Android Workstation...
".venv\Scripts\python.exe" -m NIGHTWIRE

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] NIGHTWIRE exited with code %errorlevel%.
    pause
)