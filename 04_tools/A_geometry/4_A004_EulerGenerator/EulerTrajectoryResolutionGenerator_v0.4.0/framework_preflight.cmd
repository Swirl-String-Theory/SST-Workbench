@echo off
setlocal
cd /d "%~dp0"
python framework_preflight.py
exit /b %ERRORLEVEL%
