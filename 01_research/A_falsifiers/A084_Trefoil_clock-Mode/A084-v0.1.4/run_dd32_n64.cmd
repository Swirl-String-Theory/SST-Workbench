@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
set "OUT=..\A084-v0.1.2-outputs"
python -m trefoil_clock.native_dd32_bridge --config configs\native_screen_n64.json --backend intel-dd32 --output "%OUT%\native_intel_dd32_n64" %*
if errorlevel 1 exit /b 1
