@echo off
setlocal
cd /d "%~dp0"
python -m euler_diagnoser --gui
if errorlevel 1 (
  echo.
  echo GUI launch failed. Install dependencies: python -m pip install -r requirements.txt
  pause
)
