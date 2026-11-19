@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
python -m trefoil_clock.native_dd32_bridge --config configs\native_smoke_n16.json --backend cpu --output "..\A084-v0.1.2-outputs\cpu_fp64_pair_n16"
if errorlevel 1 exit /b 1
