@echo off
setlocal
py -3.14 -B "%~dp0test_patch.py" %*
exit /b %ERRORLEVEL%
