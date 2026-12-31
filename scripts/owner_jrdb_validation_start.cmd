@echo off
setlocal
where py.exe >nul 2>nul
if errorlevel 1 (
    echo Python launcher was not found. Please check your Python installation.
    pause
    exit /b 2
)
py -3 -B "%~dp0owner_jrdb_opponent_validation.py"
set "result=%errorlevel%"
echo.
echo Report exit code: %result%
pause
exit /b %result%
