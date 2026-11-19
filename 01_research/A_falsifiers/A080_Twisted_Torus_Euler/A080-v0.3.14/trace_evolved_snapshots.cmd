@echo off
setlocal
cd /d "%~dp0"
if defined SST_NATIVE_DD32_PYTHON (set "PY=%SST_NATIVE_DD32_PYTHON%") else (set "PY=python")
"%PY%" -u trace_evolved_snapshots.py %*
exit /b %ERRORLEVEL%
