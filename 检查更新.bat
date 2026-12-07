@echo off
setlocal
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  if exist "C:\Python314\python.exe" set "PY=C:\Python314\python.exe"
)
if not defined PY (
  echo Python not found. Install Python 3.10 or newer, then run this file again.
  pause
  exit /b 1
)

echo Checking GitHub releases for a new version...
echo.
%PY% "%~dp0updater.py" --check
echo.
set /p ANS=Install the update now? (y/N):
if /i "%ANS%"=="y" (
  echo.
  %PY% "%~dp0updater.py" --apply
) else (
  echo Cancelled.
)
echo.
pause
