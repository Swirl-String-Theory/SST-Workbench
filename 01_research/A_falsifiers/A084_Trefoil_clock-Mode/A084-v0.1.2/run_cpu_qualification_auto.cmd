@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
if not defined SST_EULER_GENERATOR_ROOT (echo BLOCKED: SST_EULER_GENERATOR_ROOT missing & exit /b 2)
if not defined SST_A075_SOURCE_ROOT (echo BLOCKED: SST_A075_SOURCE_ROOT missing & exit /b 2)
python -m trefoil_clock.runner --config configs\qualification_Ruban_n208_L4_auto.json --backend cpu --require-upstream --output "..\A084-v0.1.2-outputs\cpu_fp64_n208_qualification"
if errorlevel 1 exit /b 1
