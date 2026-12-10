@echo off
rem Called from a launcher with SETLOCAL. No global PATH Python fallback.
if defined A054_WORKBENCH_ROOT goto explicit_root
for %%I in ("%~dp0.") do set "A054_WB=%%~fI"
:find_root
if exist "%A054_WB%\.sst-workbench-root" goto root_found
for %%I in ("%A054_WB%\..") do set "A054_PARENT=%%~fI"
if /I "%A054_PARENT%"=="%A054_WB%" goto missing_root
set "A054_WB=%A054_PARENT%"
goto find_root
:explicit_root
for %%I in ("%A054_WORKBENCH_ROOT%") do set "A054_WB=%%~fI"
:root_found
if not exist "%A054_WB%\.sst-workbench-root" goto missing_root
if not defined A054_PYTHON set "A054_PYTHON=%A054_WB%\.venv\Scripts\python.exe"
if not exist "%A054_PYTHON%" goto missing_python
for %%I in ("%A054_PYTHON%") do set "A054_PYTHON=%%~fI"
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "SST_PYTHON=%A054_PYTHON%"
set "SST_WORKBENCH_ROOT=%A054_WB%"
echo [ENV] Workbench: "%A054_WB%"
echo [ENV] Python: "%A054_PYTHON%"
"%A054_PYTHON%" -B "%~dp0check_env.py" --interpreter-only
exit /b %ERRORLEVEL%
:missing_root
echo [BLOCKED] Workbench root marker not found. Set A054_WORKBENCH_ROOT to the Workbench root.
exit /b 2
:missing_python
echo [BLOCKED] Local Python not found: "%A054_PYTHON%"
echo Set A054_PYTHON to an existing virtual environment's python.exe. No global fallback.
exit /b 2
