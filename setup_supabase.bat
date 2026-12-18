@echo off
title MOIMINGLE - connect Supabase
cd /d "%~dp0"
echo ==========================================
echo   Connect MOIMINGLE to Supabase Storage
echo ==========================================
echo.
echo Find these in Supabase: Project Settings ^> API
echo   - Project URL
echo   - service_role key (the SECRET one, not anon)
echo And create a PUBLIC bucket in Storage first.
echo.
set /p SBURL=Paste Project URL: 
set /p SBKEY=Paste service_role key: 
set /p SBBUCKET=Bucket name (press Enter for moimingle): 
if "%SBBUCKET%"=="" set SBBUCKET=moimingle
> .env echo SUPABASE_URL=%SBURL%
>> .env echo SUPABASE_SERVICE_KEY=%SBKEY%
>> .env echo SUPABASE_BUCKET=%SBBUCKET%
echo.
echo Saved to .env  (never share or upload this file)
echo Testing the connection...
call venv\Scripts\activate.bat
python manage.py check_storage
echo.
pause
