@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
python -m pytest -q tests
if errorlevel 1 exit /b 1
echo Unit tests PASS. GPU and heavy Euler science are NOT run by run_all.cmd.
