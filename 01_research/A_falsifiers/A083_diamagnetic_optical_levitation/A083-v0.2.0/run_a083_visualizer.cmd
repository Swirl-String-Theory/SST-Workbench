@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else if exist ".venv\Scripts\python.exe" (set "PY=%CD%\.venv\Scripts\python.exe") else (set "PY=python")
set "PYTHONPATH=%CD%;%PYTHONPATH%"
"%PY%" -m tools.build_photothermal_pdf
exit /b %ERRORLEVEL%
