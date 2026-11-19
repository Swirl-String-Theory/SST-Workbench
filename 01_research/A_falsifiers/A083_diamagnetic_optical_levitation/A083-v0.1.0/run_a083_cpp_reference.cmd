@echo off
setlocal
cd /d "%~dp0"
if not defined SST_PYTHON (set "PY=python") else (set "PY=%SST_PYTHON%")
"%PY%" tools\run_cpp_reference.py
exit /b %ERRORLEVEL%
