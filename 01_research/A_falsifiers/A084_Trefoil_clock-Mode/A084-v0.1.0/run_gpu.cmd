@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
set "DEV=%~1"
if "%DEV%"=="" set "DEV=xpu"
python -m trefoil_clock.runner --config configs\smoke_plus.json --output "..\SST_TrefoilClockModes_v0.1.0-outputs\gpu_%DEV%" --backend gpu --device %DEV% --precision fp32
if errorlevel 1 exit /b 1
REM Real GPU execution must be separately verified; no CPU fallback.
