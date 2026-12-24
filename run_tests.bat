@echo off
setlocal
cd /d "%~dp0"
title DevShelf tests
if not exist ".venv\Scripts\python.exe" (
  echo Run start.bat once first, then run this again.
  pause
  exit /b 1
)
echo Installing test tools into .venv (first time only)...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements-dev.txt
cd backend
"..\.venv\Scripts\python.exe" -m pytest -q
echo.
pause
