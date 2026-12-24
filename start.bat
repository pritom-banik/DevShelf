@echo off
setlocal
cd /d "%~dp0"
title DevShelf

REM ---- find Python (py launcher first) ----
set "PYEXE="
where py >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE (
  where python >nul 2>&1 && set "PYEXE=python"
)
if not defined PYEXE (
  echo Python was not found. Install Python 3.10 or newer from https://www.python.org/ and try again.
  pause
  exit /b 1
)

REM ---- one-time setup: private virtual environment for DevShelf itself ----
if not exist ".venv\Scripts\python.exe" (
  echo Setting up DevShelf for the first time. This needs internet and takes a minute...
  %PYEXE% -m venv .venv
  if errorlevel 1 goto :fail
)

fc /b requirements.txt ".venv\requirements.installed" >nul 2>&1
if errorlevel 1 (
  echo Installing DevShelf's own Python packages into .venv ...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
  if errorlevel 1 goto :fail
  copy /y requirements.txt ".venv\requirements.installed" >nul
)

REM ---- interface: already built and shipped in frontend\dist; rebuild only if missing ----
if not exist "frontend\dist\index.html" (
  where npm >nul 2>&1
  if errorlevel 1 (
    echo The interface is not built and Node.js was not found. DevShelf will show a basic page.
  ) else (
    echo Building the interface. First time only, needs internet...
    pushd frontend
    call npm install --no-audit --no-fund
    call npm run build
    popd
  )
)

REM ---- start ----
".venv\Scripts\python.exe" backend\run.py
if errorlevel 1 goto :fail
exit /b 0

:fail
echo.
echo DevShelf could not start. See the message above.
pause
exit /b 1
