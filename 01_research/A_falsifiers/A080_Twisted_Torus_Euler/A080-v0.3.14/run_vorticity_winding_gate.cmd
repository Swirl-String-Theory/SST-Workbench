@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 15
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else (set "PY=python")
"%PY%" -u run_vorticity_winding_gate.py %*
exit /b %ERRORLEVEL%
