@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" launch_local.py
if errorlevel 1 goto failed
goto done
:failed
echo Startup unsuccessful. Read the message above and consult README.md.
:done
pause
