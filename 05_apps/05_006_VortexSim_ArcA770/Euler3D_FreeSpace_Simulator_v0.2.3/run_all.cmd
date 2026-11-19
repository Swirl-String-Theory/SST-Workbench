@echo off
setlocal
cd /d "%~dp0"
if /I "%~1"=="GUI" (call run_gui.cmd & goto :done)
if /I "%~1"=="GUI_DESKTOP" (call run_gui.cmd DESKTOP & goto :done)
if /I "%~1"=="GUI_VULKAN" (call run_gui.cmd VULKAN & goto :done)
if /I "%~1"=="TEST" (python -m pytest -q tests & goto :done)
if /I "%~1"=="PREFLIGHT" (python -m free_euler preflight & goto :done)
if /I "%~1"=="STATIC" (python -m free_euler static --samples 1024 --sigmas 0.012 0.020 0.040 & goto :done)
if /I "%~1"=="RING_BENCHMARK" (python -m free_euler ring-benchmark --grid 48 --box 6 --sigma .3 & goto :done)
if /I "%~1"=="COUPLING" (python -m free_euler coupling --samples 512 --sigma 0.2 & goto :done)
if /I "%~1"=="RING" (python -m free_euler euler --geometry ring --backend numpy --grid 24 --box 6 --sigma 0.4 --t-end .006 & goto :done)
if /I "%~1"=="RUBAN" (python -m free_euler euler --geometry ruban --backend numpy --grid 24 --box 6 --sigma 0.4 --t-end .006 & goto :done)
if /I "%~1"=="DUAL" (python -m free_euler dual --gpu-backend xpu --geometry ring & goto :done)
if /I "%~1"=="GPU_XPU" (python -m free_euler euler --geometry ring --backend xpu --precision float32 & goto :done)
if /I "%~1"=="GPU_CUDA" (python -m free_euler euler --geometry ring --backend cuda --precision float32 & goto :done)
if /I "%~1"=="PROVIDER_PREFLIGHT" (python -m free_euler provider-preflight & goto :done)
if /I "%~1"=="PROVIDER_IMPORT" (
  if "%~2"=="" goto :provider_usage
  if "%~3"=="" goto :provider_usage
  python -m free_euler provider-import --cpu-archive "%~2" --gpu-archive "%~3" --require-live
  goto :done
)
if /I "%~1"=="ARCHIVE" (python -m free_euler archive & goto :done)
if /I "%~1"=="CERTIFY" (python -m free_euler certify & goto :done)
echo Usage: run_all.cmd GUI^|GUI_DESKTOP^|GUI_VULKAN^|TEST^|PREFLIGHT^|STATIC^|RING_BENCHMARK^|COUPLING^|RING^|RUBAN^|DUAL^|GPU_XPU^|GPU_CUDA^|PROVIDER_PREFLIGHT^|PROVIDER_IMPORT cpu.zip gpu.zip^|ARCHIVE^|CERTIFY
exit /b 1
:provider_usage
echo ERROR: PROVIDER_IMPORT requires TWO archives from EulerTrajectoryResolutionGenerator v0.4.0.
echo Usage: run_all.cmd PROVIDER_IMPORT "path\to\a075_ruban_CPU.zip" "path\to\a075_ruban_GPU.zip"
echo A075_Hydrodynamische_Resonante_Invanging_*-outputs.zip are NOT Generator run archives.
exit /b 2
:done
exit /b %ERRORLEVEL%
