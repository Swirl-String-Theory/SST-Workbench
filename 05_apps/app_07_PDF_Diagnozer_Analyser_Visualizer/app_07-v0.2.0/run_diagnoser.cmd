@echo off
setlocal
cd /d "%~dp0"
python -m app07 gui
exit /b %errorlevel%
