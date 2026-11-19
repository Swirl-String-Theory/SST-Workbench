@echo off
setlocal
cd /d "%~dp0"
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else (set "PY=python")
"%PY%" install_safe.py %*
exit /b %ERRORLEVEL%
