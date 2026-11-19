@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else if exist ".venv\Scripts\python.exe" (set "PY=%CD%\.venv\Scripts\python.exe") else (set "PY=python")
"%PY%" -c "import numpy, scipy, matplotlib, pytest, reportlab" >nul 2>&1
if errorlevel 1 (
 echo [A083] Missing Python packages. First run: install_requirements.cmd
 exit /b 10
)
echo [A083] Checking embedded Framework source hashes ...
"%PY%" -c "from framework_bootstrap import resolve_framework_root; print(resolve_framework_root())"
if errorlevel 1 exit /b 11
echo [A083] Running reference unit tests ...
"%PY%" -m pytest -q tests
if errorlevel 1 exit /b 12
echo [A083] Running synthetic reference and rendering figures ...
"%PY%" tools\run_baseline.py
if errorlevel 1 exit /b 13
echo [A083] Reference output: ..\A083-v0.3.1-outputs\reference\
exit /b 0
