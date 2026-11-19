@echo off
setlocal
cd /d "%~dp0"
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else if exist ".venv\Scripts\python.exe" (set "PY=.venv\Scripts\python.exe") else (set "PY=python")
"%PY%" -u run_all.py --gpu required %*
exit /b %ERRORLEVEL%
