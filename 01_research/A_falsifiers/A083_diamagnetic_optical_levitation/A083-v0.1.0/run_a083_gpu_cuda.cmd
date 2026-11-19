@echo off
setlocal
cd /d "%~dp0"
if not defined SST_PYTHON (set "PY=python") else (set "PY=%SST_PYTHON%")
"%PY%" tools\run_gpu.py --provider cuda
exit /b %ERRORLEVEL%
