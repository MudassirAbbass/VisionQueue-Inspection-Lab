@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" app.py
) else if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" (
  "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" app.py
) else (
  where py >nul 2>nul
  if errorlevel 1 (python app.py) else (py -3 app.py)
)
if errorlevel 1 (
  echo Launch failed. See README.md and run Setup.cmd if packages are missing.
  pause
)
