@echo off
setlocal
title ARC RACE - local JV-Data HR result reference
echo.
echo ARC RACE / JRA-VAN HR payout reference
echo Reads RACE once and saves only 3-ren-tan payouts and refund horse numbers.
echo Odds and popularity are not read into the output or evaluation.
echo This does not bypass JRA access controls and is not JRA website verification.
echo.
set /p "CONFIRM=Type YES to read RACE once (Enter = cancel): "
if /I not "%CONFIRM%"=="YES" (
  echo ARC_RACE_HR_RESULT=CANCELLED
  pause
  exit /b 0
)
set /p "TARGET_DAY=Race date YYYYMMDD (Enter = default race day): "
where py >nul 2>nul
if errorlevel 1 (
  echo ARC_RACE_HR_RESULT=PYTHON_LAUNCHER_UNAVAILABLE
  pause
  exit /b 3
)
if "%TARGET_DAY%"=="" (
  py -3-64 "%~dp0windows_jvlink_hr_result_preview.py" --revision
) else (
  py -3-64 "%~dp0windows_jvlink_hr_result_preview.py" --revision --date "%TARGET_DAY%"
)
set "READ_EXIT=%ERRORLEVEL%"
echo.
echo Reference only. It never changes saved predictions or official ROI.
pause
exit /b %READ_EXIT%
