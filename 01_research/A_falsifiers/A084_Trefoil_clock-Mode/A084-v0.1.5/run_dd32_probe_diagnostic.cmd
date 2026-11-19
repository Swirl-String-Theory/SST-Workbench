@echo off
setlocal EnableExtensions
cd /d "%~dp0"
python scripts\diagnose_dd32_probe.py
set "RC=%ERRORLEVEL%"
echo.
echo Probe diagnostic finished with exit code %RC%.
exit /b %RC%
