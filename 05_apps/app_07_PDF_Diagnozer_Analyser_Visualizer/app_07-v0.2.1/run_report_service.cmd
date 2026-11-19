@echo off
setlocal
cd /d "%~dp0"
python -m app07 gui
if errorlevel 1 exit /b %errorlevel%
