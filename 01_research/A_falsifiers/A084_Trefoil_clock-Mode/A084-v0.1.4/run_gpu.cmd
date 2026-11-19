@echo off
setlocal
cd /d "%~dp0"
REM v0.1.2: Intel Arc defaults to NATIVE DD32 full Euler pair, never PyTorch FP32.
if "%~1"=="" goto INTEL
if /I "%~1"=="xpu" goto INTEL
if /I "%~1"=="intel-dd32" goto INTEL
if /I "%~1"=="cuda" goto CUDA
 echo Usage: run_gpu.cmd [xpu^|cuda]
 exit /b 2
:INTEL
call run_dd32_smoke.cmd
exit /b %errorlevel%
:CUDA
set "PYTHONPATH=%CD%\src"
python -m trefoil_clock.runner --config configs\smoke_plus.json --output "..\A084-v0.1.2-outputs\gpu_cuda_fp64_smoke" --backend gpu --device cuda --precision fp64
exit /b %errorlevel%
