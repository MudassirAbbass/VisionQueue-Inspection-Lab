@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call Setup.cmd
if errorlevel 1 exit /b 1
set "HOST=127.0.0.1"
if not defined PORT set "PORT=8925"
echo VisionQueue - open http://127.0.0.1:%PORT% in your browser
".venv\Scripts\python.exe" server.py
if errorlevel 1 pause
