@echo off
setlocal
cd /d "%~dp0"
if not defined SST_PYTHON set "SST_PYTHON=python"
"%SST_PYTHON%" -m unittest discover -s tests -v
if errorlevel 1 exit /b 2
"%SST_PYTHON%" -m khret.main %*
exit /b %ERRORLEVEL%
