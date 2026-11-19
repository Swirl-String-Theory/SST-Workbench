@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
REM Use Intel oneAPI developer command prompt with MSVC x64 available.
python scripts\build_native_sycl_dd32.py %*
if errorlevel 1 exit /b 1
echo BUILD+DEVICE_PROBE passed. No A084 science claimed.
