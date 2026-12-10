@echo off
setlocal EnableExtensions
set "PYTHONDONTWRITEBYTECODE=1"
py -3.14 -B "%~dp0test_adapter.py" %*
exit /b %ERRORLEVEL%
