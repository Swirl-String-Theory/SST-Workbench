@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
set "DEV=%~1"
if "%DEV%"=="" set "DEV=xpu"
REM EXPLICIT noncertified torch FP32 screening lane only.
python -m trefoil_clock.runner --config configs\smoke_plus.json --output "..\A084-v0.1.2-outputs\gpu_fp32_explicit_%DEV%" --backend gpu --device %DEV% --precision fp32
exit /b %errorlevel%
