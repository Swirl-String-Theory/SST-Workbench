@echo off
setlocal EnableExtensions
set "PYTHONDONTWRITEBYTECODE=1"
py -3.14 -B "%~dp0run_full_app07.py" %*
exit /b %ERRORLEVEL%
