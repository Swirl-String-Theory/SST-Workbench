@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (set "MODE=BASIC") else (set "MODE=%~1")
REM Protocol FREEZE/REPORT_ONLY should not bootstrap/install a GPU environment.
REM Actual scientific execution and hardware preflight still fail closed.
set "NEEDS_GPU_ENV=0"
if /I "%MODE%"=="BACKEND_PREFLIGHT" set "NEEDS_GPU_ENV=1"
if /I "%MODE%"=="BASIC" set "NEEDS_GPU_ENV=1"
if /I "%MODE%"=="FULL" set "NEEDS_GPU_ENV=1"
if /I "%MODE%"=="CERTIFY" set "NEEDS_GPU_ENV=1"
if "%NEEDS_GPU_ENV%"=="1" if not defined SST_PYTHON (
  call "%~dp0gpu_env_setup.cmd"
  if errorlevel 1 exit /b 12
)
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else if exist ".venv\Scripts\python.exe" (set "PY=.venv\Scripts\python.exe") else (set "PY=python")
set "PYTHONPATH=%CD%;%PYTHONPATH%"
"%PY%" -u progress_supervisor.py "%MODE%"
exit /b %ERRORLEVEL%
