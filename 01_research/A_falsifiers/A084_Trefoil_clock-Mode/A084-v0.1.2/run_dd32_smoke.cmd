@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
set "OUT=..\A084-v0.1.2-outputs"
REM Requires actual Intel SYCL GPU: no CPU fallback.
python -m trefoil_clock.native_dd32_bridge --config configs\native_smoke_n16.json --backend intel-dd32 --output "%OUT%\native_intel_dd32_smoke_n16" %*
if errorlevel 1 exit /b 1
echo Completed native DD32 paired Euler SCREENING; not a physical eigenmode PASS.
