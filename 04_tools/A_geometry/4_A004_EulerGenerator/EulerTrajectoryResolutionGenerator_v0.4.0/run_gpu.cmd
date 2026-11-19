@echo off
setlocal
cd /d "%~dp0"
python -m resolver.gpu_run %*
exit /b %ERRORLEVEL%
