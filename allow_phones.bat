@echo off
rem Lets phones on your own Wi-Fi send a photo to the game. Run it once, or let the
rem game start it. Windows asks for permission first. backend\allow_phones.py says
rem exactly what it changes. To undo it, run:  allow_phones.bat undo
setlocal
cd /d "%~dp0"
title Allow phones
if /i "%~2"=="again" goto work
fltmc >nul 2>nul
if not errorlevel 1 goto work
powershell -NoProfile -Command "Start-Process -Verb RunAs -FilePath '%~f0' -ArgumentList '%~1.','again'"
exit /b

:work
set "WHAT="
if /i "%~1"=="undo" set "WHAT=undo"
if /i "%~1"=="undo." set "WHAT=undo"
if not exist pipeline\.venv\Scripts\python.exe (
  echo   Double-click setup_avatars.bat first.
  pause
  exit /b 1
)
pipeline\.venv\Scripts\python.exe -I backend\allow_phones.py %WHAT%
if errorlevel 1 (
  pause
  exit /b 1
)
timeout /t 5
