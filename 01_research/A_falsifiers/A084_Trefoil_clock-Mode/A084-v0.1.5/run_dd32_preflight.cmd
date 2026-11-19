@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
python -m trefoil_clock.native_dd32_bridge --config configs\native_smoke_n16.json --backend intel-dd32 --preflight-only
if errorlevel 1 exit /b 1
python -m trefoil_clock.native_dd32_bridge --config configs\native_screen_n128.json --backend intel-dd32 --preflight-only
if errorlevel 1 exit /b 1
python -m trefoil_clock.native_dd32_bridge --config configs\native_qualification_n256_BLOCKED.json --backend intel-dd32 --preflight-only
