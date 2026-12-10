@echo off
setlocal
cd /d "%~dp0"
if not defined SST_PYTHON set "SST_PYTHON=python"
"%SST_PYTHON%" -m khret.workbench --execute-euler %*
exit /b %ERRORLEVEL%
