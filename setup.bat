@echo off
setlocal
cd /d "%~dp0"

echo [NIGHTWIRE OMEGA] Initializing Python Virtual Environment...
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -m venv .venv
) else (
  python -m venv .venv
)

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Could not create virtual environment. Install Python 3.10+ and enable PATH.
  pause
  exit /b 1
)

echo [NIGHTWIRE OMEGA] Installing dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt

if not exist config.json copy config.example.json config.json
if not exist "data" mkdir "data"
if not exist "logs" mkdir "logs"
if not exist "captures" mkdir "captures"
if not exist "downloads" mkdir "downloads"

echo.
echo =====================================================================
echo  Setup complete! NIGHTWIRE OMEGA is ready.
echo  Launch the desktop lab using run.bat or:
echo  & ".\.venv\Scripts\python.exe" -m NIGHTWIRE
echo =====================================================================
pause
