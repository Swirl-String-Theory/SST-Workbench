@echo off
setlocal
if not defined SST_PYTHON set "SST_PYTHON=python"
set "PYTHONPATH=%~dp0overlay;%PYTHONPATH%"
"%SST_PYTHON%" -m pytest -q "%~dp0tests"
exit /b %errorlevel%
