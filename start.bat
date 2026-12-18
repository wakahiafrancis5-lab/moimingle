@echo off
title MOIMINGLE
cd /d "%~dp0"
if not exist venv (
  echo Run setup.bat first.
  pause
  exit /b 1
)
call venv\Scripts\activate.bat
echo Checking packages...
pip install -r requirements.txt -q --disable-pip-version-check
python manage.py migrate --noinput
start "" http://127.0.0.1:8000
python manage.py runserver
pause
