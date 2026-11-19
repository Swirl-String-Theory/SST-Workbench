@echo off
setlocal
cd /d "%~dp0"
if not defined SST_PYTHON (set "PY=python") else (set "PY=%SST_PYTHON%")
"%PY%" -m pytest -q tests
if errorlevel 1 exit /b 2
"%PY%" tools\run_baseline.py
exit /b %ERRORLEVEL%
