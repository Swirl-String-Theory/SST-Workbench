@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 15
if defined SST_CUDA_PYTHON (
  set "PY=%SST_CUDA_PYTHON%"
) else (
  set "PY=%LOCALAPPDATA%\SST\gpu-envs\.venv-a080-cuda-sm61\Scripts\python.exe"
)
if not exist "%PY%" (
  echo [A080] CUDA Python missing: %PY%
  echo Execute setup_cuda_pascal.cmd or configure SST_CUDA_PYTHON.
  exit /b 12
)
"%PY%" -u run_precision_gpu.py --provider cuda --precision float64 %*
exit /b %ERRORLEVEL%
