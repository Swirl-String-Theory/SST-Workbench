@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if "%~1"=="" (
  echo Usage: RUN_PATCH_ALL.cmd UNIQUE_RUN_ID
  exit /b 2
)
set "RUN_ID=%~1"
set "OUT=%CD%\A075_Hydrodynamische_Resonante_Invanging_v0.2.15.2-outputs\%RUN_ID%"
call run_all.cmd VERIFY
if errorlevel 1 exit /b 3
call run_all.cmd PATCH_PILOT "%RUN_ID%"
if errorlevel 1 exit /b 3
call run_all.cmd PARITY_CPP "%OUT%"
set "CPP_STATUS=%ERRORLEVEL%"
call run_all.cmd PARITY_INTEL_DD32 "%OUT%"
set "INTEL_STATUS=%ERRORLEVEL%"
call run_all.cmd PARITY_CUDA_FP64 "%OUT%"
set "CUDA_STATUS=%ERRORLEVEL%"
call run_all.cmd NATIVE_COLLECT "%OUT%"
if errorlevel 1 exit /b 3
call run_all.cmd REPORT_PATCH "%OUT%"
if errorlevel 1 exit /b 3
echo.
echo Native CPP=%CPP_STATUS% Intel=%INTEL_STATUS% CUDA=%CUDA_STATUS%
echo Scientific status in "%OUT%\SCIENTIFIC_ASSESSMENT.json"
echo NOTE: No continuum equilibrium or full 2-lane scientific certification asserted.
if not "%CPP_STATUS%"=="0" exit /b 3
if "%INTEL_STATUS%"=="0" exit /b 0
if "%CUDA_STATUS%"=="0" exit /b 0
exit /b 3
