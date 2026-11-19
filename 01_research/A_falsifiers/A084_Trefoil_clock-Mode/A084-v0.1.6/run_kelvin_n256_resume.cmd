@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src;%CD%"
if "%~1"=="" (
 echo Usage: run_kelvin_n256_resume.cmd "..\A084-v0.1.6-outputs\kelvin_n256_YYYY..."
 exit /b 2
)
python scripts\kelvin_campaign.py --resume "%~1" --max-level dt_quarter
exit /b %ERRORLEVEL%
