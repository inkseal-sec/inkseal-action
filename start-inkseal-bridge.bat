@echo off
title INKSEAL Local Bridge
python "%~dp0inkseal_bridge.py"
if errorlevel 1 python3 "%~dp0inkseal_bridge.py"
pause
