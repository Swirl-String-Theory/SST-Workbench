@echo off
setlocal
cd /d "%~dp0"
REM This calls official v0.4.0 / Framework v1.1.2 preflight. It is technical,
REM not a strict frozen scientific certification. No heavy n128/n256 run.
if not defined SST_EULER_GENERATOR_ROOT (
 echo BLOCKED: define exact SST_EULER_GENERATOR_ROOT first.
 exit /b 2
)
if not defined SST_A075_SOURCE_ROOT (
 echo BLOCKED: define exact SST_A075_SOURCE_ROOT first.
 exit /b 2
)
call run_all.cmd || exit /b 1
call run_framework_preflight.cmd || exit /b 1
call build_dd32_native.cmd --toolchain-check || exit /b 1
call build_dd32_native.cmd || exit /b 1
call run_cpu_pair_smoke.cmd || exit /b 1
call run_dd32_smoke.cmd || exit /b 1
set "PYTHONPATH=%CD%\src"
python scripts\compare_native_pair.py ^
 --cpu "..\A084-v0.1.2-outputs\cpu_fp64_pair_n16" ^
 --gpu "..\A084-v0.1.2-outputs\native_intel_dd32_smoke_n16" ^
 --output "..\A084-v0.1.2-outputs\pair_comparison_n16.json"
if errorlevel 1 exit /b 1
echo FINISHED: Technical screening only. Eigenmode and certification are still BLOCKED.
