@echo off
rem Makes the game that you can share: builds\Fighter-<version>-windows.zip
rem Needs setup_avatars.bat to have run once. You can also drag the Godot program onto this file.
setlocal
cd /d "%~dp0"
title Make the game
if not exist pipeline\.venv\Scripts\python.exe (
  echo   Double-click setup_avatars.bat first.
  pause
  exit /b 1
)
pipeline\.venv\Scripts\python.exe tools\release\build.py %1
if errorlevel 1 (
  echo   Something went wrong. Send a picture of this window to Claude.
  pause
  exit /b 1
)
explorer builds
pause
