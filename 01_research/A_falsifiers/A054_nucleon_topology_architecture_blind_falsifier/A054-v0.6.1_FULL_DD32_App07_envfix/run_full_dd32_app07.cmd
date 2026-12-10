@echo off
setlocal EnableExtensions
call "%~dp0resolve_env.cmd"
if errorlevel 1 exit /b 2
"%A054_PYTHON%" -B "%~dp0check_env.py"
if errorlevel 1 exit /b 2
"%A054_PYTHON%" -B "%~dp0run_full_app07.py" --workbench "%A054_WB%" %*
exit /b %ERRORLEVEL%
