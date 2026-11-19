@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 15
if defined SST_INTEL_PYTHON (
  set "PY=%SST_INTEL_PYTHON%"
) else (
  set "PY=%LOCALAPPDATA%\SST\gpu-envs\.venv-sst-falsifier-intel\Scripts\python.exe"
)
if not exist "%PY%" (
  echo [A080] Intel XPU Python not found: %PY%
  echo Set SST_INTEL_PYTHON to an Intel torch XPU environment.
  exit /b 12
)
"%PY%" -u run_precision_gpu.py --provider intel --precision dd32 %*
exit /b %ERRORLEVEL%
