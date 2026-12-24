@echo off
setlocal
cd /d "%~dp0"
title Avatar maker setup
set "PYTHONPATH="
set "PYTHONHOME="
echo.
echo   Installing the avatar maker. This downloads about 290 MB, once.
echo.

rem uv is a small tool that installs Python and packages in one folder.
set "UV=uv"
where uv >nul 2>nul
if not errorlevel 1 goto have_uv
set "UV=%USERPROFILE%\.local\bin\uv.exe"
if exist "%UV%" goto have_uv
echo   Step 1 of 3: installing uv
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
if not exist "%UV%" goto failed

:have_uv
echo   Step 2 of 3: installing Python and the image tools
"%UV%" venv --managed-python --python 3.12 --allow-existing pipeline\.venv
if errorlevel 1 goto failed
"%UV%" pip install --python pipeline\.venv\Scripts\python.exe --no-deps -r pipeline\requirements.txt
if errorlevel 1 goto failed

echo   Step 3 of 3: checking that it works
pipeline\.venv\Scripts\python.exe pipeline\setup_check.py
if errorlevel 1 goto failed

echo.
echo   Done. Start the game and choose a way to play, then TAKE MY PHOTO.
echo.
pause
exit /b 0

:failed
echo.
echo   Something went wrong. Send a picture of this window to Claude.
echo.
pause
exit /b 1
