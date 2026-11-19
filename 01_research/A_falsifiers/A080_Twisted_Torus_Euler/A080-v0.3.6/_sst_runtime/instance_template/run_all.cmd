@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (set "MODE=BASIC") else (set "MODE=%~1")
if not defined SST_PYTHON if /I "__PROFILE__"=="gpu" (
  call "%~dp0gpu_env_setup.cmd"
  if errorlevel 1 exit /b 12
)
if not defined SST_PYTHON if /I "__PROFILE__"=="multilibrary_gpu" (
  call "%~dp0gpu_env_setup.cmd"
  if errorlevel 1 exit /b 12
)
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else if exist ".venv\Scripts\python.exe" (set "PY=.venv\Scripts\python.exe") else (set "PY=python")
set "PYTHONPATH=%CD%;%PYTHONPATH%"
"%PY%" -u progress_supervisor.py "%MODE%"
exit /b %ERRORLEVEL%
