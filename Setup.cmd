@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (python -m venv .venv) else (py -3.12 -m venv .venv)
)
if not exist ".venv\Scripts\python.exe" goto fail
".venv\Scripts\python.exe" -m pip install -r requirements-service.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" fetch_assets.py
if errorlevel 1 goto fail
echo Ready. Double-click Start.cmd to launch.
pause
exit /b 0
:fail
echo Check Python 3.11 or 3.12 and your network connection.
pause
exit /b 1
