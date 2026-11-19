@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
set "OUT=..\A084-v0.1.2-outputs"

if not exist "src\trefoil_clock\native_dd32_bridge.py" (
  echo ERROR: Plaats dit script in de map A084-v0.1.2.
  exit /b 2
)
if not exist "%OUT%" mkdir "%OUT%"

echo.
echo [1/11] Python regression tests
call run_all.cmd || goto :FAIL

echo.
echo [2/11] Native DD32 memory ladder and N128 preflight
python scripts\plan_dd32_memory.py || goto :FAIL
python -m trefoil_clock.native_dd32_bridge --config configs\native_screen_n128.json --backend intel-dd32 --preflight-only || goto :FAIL

echo.
echo [3/11] Existing native SYCL binary check
if not exist "vendor\a080_native_sycl\a080_native_dd32_euler.exe" (
  call build_dd32_native.cmd || goto :FAIL
) else (
  echo Existing native DD32 binary found; build not repeated.
)

echo.
echo [4/11] G0 source preflight only if both pinned source roots are configured
if defined SST_EULER_GENERATOR_ROOT (
  if defined SST_A075_SOURCE_ROOT (
    call run_framework_preflight.cmd || goto :FAIL
  ) else (
    echo G0 BLOCKED: SST_A075_SOURCE_ROOT not set. Continuing numerical SCREENING only.
  )
) else (
  echo G0 BLOCKED: SST_EULER_GENERATOR_ROOT not set. Continuing numerical SCREENING only.
)

echo.
echo [5/11] N64 GPU DD32 and CPU FP64 paired Euler
if not exist "%OUT%\native_intel_dd32_n64\run.json" (
  if exist "%OUT%\native_intel_dd32_n64" (
    echo ERROR: Incomplete N64 GPU folder already exists. Preserve/inspect it before retry.
    goto :FAIL
  )
  call run_dd32_n64.cmd || goto :FAIL
) else (
  echo Reusing completed N64 GPU run.
)
if not exist "%OUT%\cpu_fp64_n64\run.json" (
  if exist "%OUT%\cpu_fp64_n64" (
    echo ERROR: Incomplete N64 CPU folder already exists. Preserve/inspect it before retry.
    goto :FAIL
  )
  python -m trefoil_clock.native_dd32_bridge --config configs\native_screen_n64.json --backend cpu --output "%OUT%\cpu_fp64_n64" || goto :FAIL
) else (
  echo Reusing completed N64 CPU run.
)

echo.
echo [6/11] N64 comparison and visualization
python scripts\compare_native_pair.py --cpu "%OUT%\cpu_fp64_n64" --gpu "%OUT%\native_intel_dd32_n64" --output "%OUT%\pair_comparison_n64.json" || goto :FAIL
python scripts\visualize_native_pair.py --run "%OUT%\native_intel_dd32_n64\run.json" --output "%OUT%\native_n64_visualizer.html" || goto :FAIL

echo.
echo [7/11] N128 GPU DD32 paired Euler (estimated 3.16 GiB, screening only)
if not exist "%OUT%\native_intel_dd32_n128\run.json" (
  if exist "%OUT%\native_intel_dd32_n128" (
    echo ERROR: Incomplete N128 GPU folder already exists. Preserve/inspect it before retry.
    goto :FAIL
  )
  python -m trefoil_clock.native_dd32_bridge --config configs\native_screen_n128.json --backend intel-dd32 --output "%OUT%\native_intel_dd32_n128" || goto :FAIL
) else (
  echo Reusing completed N128 GPU run.
)

echo.
echo [8/11] N128 CPU FP64 paired Euler (may take substantially longer)
if not exist "%OUT%\cpu_fp64_n128\run.json" (
  if exist "%OUT%\cpu_fp64_n128" (
    echo ERROR: Incomplete N128 CPU folder already exists. Preserve/inspect it before retry.
    goto :FAIL
  )
  python -m trefoil_clock.native_dd32_bridge --config configs\native_screen_n128.json --backend cpu --output "%OUT%\cpu_fp64_n128" || goto :FAIL
) else (
  echo Reusing completed N128 CPU run.
)

echo.
echo [9/11] N128 numerical comparison and visualization
python scripts\compare_native_pair.py --cpu "%OUT%\cpu_fp64_n128" --gpu "%OUT%\native_intel_dd32_n128" --output "%OUT%\pair_comparison_n128.json" || goto :FAIL
python scripts\visualize_native_pair.py --run "%OUT%\native_intel_dd32_n128\run.json" --output "%OUT%\native_n128_visualizer.html" || goto :FAIL

echo.
echo [10/11] Save current scientific limitations
> "%OUT%\CAMPAIGN_SCOPE.txt" echo A084-v0.1.2: CPU FP64 and Intel Arc native DD32 paired non-linear Euler screening.
>> "%OUT%\CAMPAIGN_SCOPE.txt" echo N64 and N128 do not qualify core resolution. N256 blocked by memory estimate.
>> "%OUT%\CAMPAIGN_SCOPE.txt" echo Pair-distance agreement is not full-field parity or an intrinsic Euler eigenmode.
>> "%OUT%\CAMPAIGN_SCOPE.txt" echo G0 requires separately verified pinned original sources. FREEZE/CERTIFY not executed by this script.
>> "%OUT%\CAMPAIGN_SCOPE.txt" echo M/K/G identification and Swirl Clock are NOT EVALUATED.

echo.
echo [11/11] Archive outputs and SHA256
python scripts\pack_outputs.py --folder "%OUT%" || goto :FAIL

echo.
echo SUCCESS: All requested diagnostic tasks completed.
echo Outputs: %OUT%
echo Scientific status: UNRESOLVED; no eigenmode/falsifier certification.
exit /b 0

:FAIL
echo.
echo ERROR: Campaign stopped at the failing step. Existing run outputs were not overwritten.
exit /b 1
