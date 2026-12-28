@echo off
title INKSEAL Agent Uninstaller v2.6.1
echo ============================================================
echo   INKSEAL Agent Uninstaller v2.6.1
echo ============================================================
echo.
echo [1/4] Stopping all running INKSEAL Agent processes...
taskkill /F /IM INKSEAL-Agent.exe >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":47821 " ^| findstr "LISTENING"') do (
  taskkill /F /PID %%a >nul 2>&1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*inkseal_bridge*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1

echo [2/4] Removing inkseal:// protocol and Windows auto-start...
reg delete "HKCU\Software\Classes\inkseal" /f >nul 2>&1
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "INKSEALAgent" /f >nul 2>&1

echo [3/4] Running registered uninstaller if present...
if exist "%~dp0unins000.exe" (
  "%~dp0unins000.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
) else if exist "%LOCALAPPDATA%\INKSEAL\unins000.exe" (
  "%LOCALAPPDATA%\INKSEAL\unins000.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
)

echo [4/4] Cleaning remaining INKSEAL Agent files...
if exist "%LOCALAPPDATA%\INKSEAL" (
  rmdir /S /Q "%LOCALAPPDATA%\INKSEAL" >nul 2>&1
)

echo.
echo ============================================================
echo   INKSEAL Agent has been completely uninstalled.
echo ============================================================
pause
exit /b 0
