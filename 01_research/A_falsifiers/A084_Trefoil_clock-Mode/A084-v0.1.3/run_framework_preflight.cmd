@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
if not defined SST_EULER_GENERATOR_ROOT (
 echo BLOCKED: Please define SST_EULER_GENERATOR_ROOT to exact v0.4.0 source.
 exit /b 2
)
if not defined SST_A075_SOURCE_ROOT (
 echo BLOCKED: Please define SST_A075_SOURCE_ROOT to the pinned A075 source.
 exit /b 2
)
python -m trefoil_clock.native_dd32_bridge --config configs\native_smoke_n16.json --backend intel-dd32 --require-upstream --framework-preflight --preflight-only
exit /b %errorlevel%
