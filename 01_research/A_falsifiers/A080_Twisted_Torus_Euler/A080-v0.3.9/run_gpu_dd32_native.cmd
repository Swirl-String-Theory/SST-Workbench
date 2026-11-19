@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 15
if defined SST_NATIVE_DD32_PYTHON (
  set "PY=%SST_NATIVE_DD32_PYTHON%"
) else (
  set "PY=python"
)
"%PY%" -u run_native_sycl_dd32.py %*
exit /b %ERRORLEVEL%
