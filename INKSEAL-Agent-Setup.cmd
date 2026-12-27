@echo off
title INKSEAL Agent Setup v2.1.1 (1-Click Web Scanner)
color 0B
echo ============================================================
echo   INKSEAL Agent Setup v2.1.1 - 1-Click Web Scanner
echo   Like HP Support Assistant: Install once, scan from web!
echo ============================================================
echo.

set "INSTALL_DIR=%LOCALAPPDATA%\INKSEAL"
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"

set "PY_CMD="
where python >nul 2>&1 && set "PY_CMD=python"
if "%PY_CMD%"=="" (where py >nul 2>&1 && set "PY_CMD=py -3")

if "%PY_CMD%"=="" (
  echo [1/3] Python not found. Installing Python 3.12 silently via winget...
  winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
  set "PATH=%LOCALAPPDATA%\Programs\Python\Python312;%LOCALAPPDATA%\Programs\Python\Python312\Scripts;%PATH%"
  where python >nul 2>&1 && set "PY_CMD=python"
)

if "%PY_CMD%"=="" (
  echo [ERROR] Please install Python 3 from https://www.python.org/downloads/ and double-click this file again.
  pause
  exit /b 1
)

echo [1/3] Downloading latest INKSEAL Agent...
if exist "%~dp0inkseal_bridge.py" (
  copy /Y "%~dp0inkseal_bridge.py" "%INSTALL_DIR%\inkseal_bridge.py" >nul
) else (
  curl -fsSL "https://raw.githubusercontent.com/inkseal-sec/inkseal-action/main/inkseal_bridge.py" -o "%INSTALL_DIR%\inkseal_bridge.py"
)

echo [2/3] Registering inkseal:// browser protocol and background startup (No Admin needed)...
%PY_CMD% "%INSTALL_DIR%\inkseal_bridge.py" --install

echo [3/3] Starting INKSEAL Agent silently in background...
where pythonw >nul 2>&1
if %errorlevel%==0 (
  start "" pythonw "%INSTALL_DIR%\inkseal_bridge.py" --no-browser
) else (
  start /min "" %PY_CMD% "%INSTALL_DIR%\inkseal_bridge.py" --no-browser
)

timeout /t 2 /nobreak >nul
curl -fsS "http://127.0.0.1:47821/health" >nul 2>&1
if %errorlevel%==0 (
  echo.
  echo ============================================================
  echo   INSTALLED AND RUNNING ON http://127.0.0.1:47821 !
  echo   Return to https://tensofttech.com/inkseal/
  echo   The webpage will detect this PC and start scanning automatically.
  echo ============================================================
  timeout /t 3 >nul
  exit /b 0
) else (
  echo.
  echo [WARN] Background check failed - starting visible fallback window...
  start "" %PY_CMD% "%INSTALL_DIR%\inkseal_bridge.py" --no-browser
  timeout /t 3 >nul
  exit /b 0
)
