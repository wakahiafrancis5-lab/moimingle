@echo off
title MOIMINGLE Setup
cd /d "%~dp0"
echo ==========================================
echo   MOIMINGLE - one-time setup
echo ==========================================
python --version >nul 2>&1
if errorlevel 1 (
  echo Python is not installed. Install Python 3.11 or newer from https://www.python.org/downloads/
  echo IMPORTANT: tick "Add python.exe to PATH" during install, then run setup.bat again.
  pause
  exit /b 1
)
if not exist venv (
  echo Creating virtual environment...
  python -m venv venv
)
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo Install failed. Check your internet connection and run setup.bat again.
  pause
  exit /b 1
)
python manage.py migrate
echo.
echo Setup complete. Starting MOIMINGLE at http://127.0.0.1:8000
echo Next time, just double-click start.bat
start "" http://127.0.0.1:8000
python manage.py runserver
pause
