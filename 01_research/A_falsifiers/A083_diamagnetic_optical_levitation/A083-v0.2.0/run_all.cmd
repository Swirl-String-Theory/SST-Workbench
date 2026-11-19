@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if "%~1"=="" (set "MODE=BASIC") else (set "MODE=%~1")
REM FREEZE/SELFTEST have no GPU-science workload. BACKEND_PREFLIGHT independently probes kernels.
set "A083_GPU_REQUIRED=1"
if /I "%MODE%"=="FREEZE" set "A083_GPU_REQUIRED=0"
if /I "%MODE%"=="SELFTEST" set "A083_GPU_REQUIRED=0"
if /I "%MODE%"=="BACKEND_PREFLIGHT" set "A083_GPU_REQUIRED=0"
if /I "%MODE%"=="ATLAS_VERIFY" set "A083_GPU_REQUIRED=0"
if "%A083_GPU_REQUIRED%"=="1" if not defined SST_PYTHON (
  call "%~dp0gpu_env_setup.cmd"
  if errorlevel 1 (
    echo [A083] GPU environment is not qualified; no CPU fallback claimed.
    exit /b 12
  )
)
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else if exist ".venv\Scripts\python.exe" (set "PY=%CD%\.venv\Scripts\python.exe") else (set "PY=python")
if /I "%MODE%"=="FREEZE" if not exist "private\REVEAL_NONCE.bin" (
  echo [A083] Missing private commitment material. Extract A083_v0.2.0_OWNER_PRIVATE.zip under A083_diamagnetic_optical_levitation, keeping private/ inside A083-v0.2.0.
  exit /b 21
)
set "PYTHONPATH=%CD%;%PYTHONPATH%"
"%PY%" -u progress_supervisor.py "%MODE%"
exit /b %ERRORLEVEL%
