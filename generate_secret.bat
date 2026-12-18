@echo off
cd /d "%~dp0"
call venv\Scripts\activate.bat
python -c "import secrets; print(); print('Your SECRET_KEY (copy the line below):'); print(secrets.token_urlsafe(60))"
echo.
pause
