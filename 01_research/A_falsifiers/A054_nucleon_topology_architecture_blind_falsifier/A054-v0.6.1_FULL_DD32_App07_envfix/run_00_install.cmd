@echo off
setlocal EnableExtensions
call "%~dp0resolve_env.cmd"
if errorlevel 1 exit /b 2
rem No --upgrade: only install dependencies needed by this patch into the chosen venv.
"%A054_PYTHON%" -B -m pip install -r "%~dp0requirements-patch.txt"
if errorlevel 1 exit /b 2
"%A054_PYTHON%" -B "%~dp0check_env.py"
exit /b %ERRORLEVEL%
