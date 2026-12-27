@echo off
title INKSEAL Agent Setup v2.2.0
set "TMP_PY=%TEMP%\inkseal_bridge_setup.py"
set "PY_CMD="
where pythonw >nul 2>&1 && set "PY_CMD=pythonw"
if "%PY_CMD%"=="" (where python >nul 2>&1 && set "PY_CMD=python")
if "%PY_CMD%"=="" (where py >nul 2>&1 && set "PY_CMD=py -3")

if "%PY_CMD%"=="" (
  echo Installing Python 3.12 silently via winget...
  winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
  set "PATH=%LOCALAPPDATA%\Programs\Python\Python312;%LOCALAPPDATA%\Programs\Python\Python312\Scripts;%PATH%"
  where pythonw >nul 2>&1 && set "PY_CMD=pythonw"
  if "%PY_CMD%"=="" (where python >nul 2>&1 && set "PY_CMD=python")
)

if "%PY_CMD%"=="" (
  echo Please install Python 3 from https://www.python.org/downloads/ and run this installer again.
  pause
  exit /b 1
)

if exist "%~dp0inkseal_bridge.py" (
  copy /Y "%~dp0inkseal_bridge.py" "%TMP_PY%" >nul
) else (
  curl -fsSL "https://raw.githubusercontent.com/inkseal-sec/inkseal-action/main/inkseal_bridge.py" -o "%TMP_PY%"
)

start "" %PY_CMD% "%TMP_PY%" --gui-install
exit /b 0
