@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
  echo Usage: run_diagnoser_cli.cmd --source "C:\path\to\REPORT_ONLY.zip" --out "C:\path\analysis"
  exit /b 2
)
python -m euler_diagnoser %*
