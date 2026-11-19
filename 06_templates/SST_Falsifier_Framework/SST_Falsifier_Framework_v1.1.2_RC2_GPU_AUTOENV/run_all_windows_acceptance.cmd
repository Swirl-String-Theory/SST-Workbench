@echo off
setlocal EnableExtensions DisableDelayedExpansion
REM ======================================================================
REM SST Falsifier Framework v1.1.2 RC2 : FULL WINDOWS ACCEPTANCE
REM ======================================================================
REM 1. GPU CUDA venv (reuse or create) and device check
REM 2. Run all regressions in CUDA Python 3.13 environment
REM 3. A999 CUDA native FP64 (FREEZE/FULL/evidence/auditor)
REM 4. A999 CUDA native DD32 (FREEZE/FULL/evidence/auditor)
REM 5. GPU Intel venv (reuse or create) and device check
REM 6. Run all regressions in Intel Python 3.14 environment
REM 7. A999 Intel native DD32 (FREEZE/FULL/evidence/auditor)
REM 8. Independently verify acceptance receipts and hashes
REM Fails CLOSED: any failed stage stops later runs and forbids PASS.
REM Progress is streamed and heartbeat is printed every 15s.
REM Evidence is stored outside frozen framework/instance sources.
REM ======================================================================
set "FW=%~dp0"
for %%I in ("%FW%.") do set "FW=%%~fI"
if not defined WB if defined SST_WORKBENCH_ROOT set "WB=%SST_WORKBENCH_ROOT%"
if not defined WB set "WB=C:\workspace\projects\SST-Workbench"
if not exist "%WB%\06_templates\SST_Falsifier_Framework" (
  echo [RC2] ERROR: Workbench does not exist: "%WB%"
  exit /b 2
)
set "SST_WORKBENCH_ROOT=%WB%"
set "DATASET=%~1"
if "%DATASET%"=="" set "DATASET=%TEMP%\SST_A999_E010_trefoil_18736"
if not exist "%DATASET%\DATASET_MANIFEST.json" (
  echo [RC2] ERROR: E010 export not found at "%DATASET%"
  echo Usage: run_all_windows_acceptance.cmd "PATH_TO_E010_DATASET"
  exit /b 2
)
if not defined SST_CUDA_ARCH set "SST_CUDA_ARCH=sm_61"
where py >nul 2>nul
if not errorlevel 1 (
  set "BOOTPY=py -3"
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo [RC2] ERROR: Python 3 launcher missing.
    exit /b 2
  )
  set "BOOTPY=python"
)
if defined SST_ACCEPTANCE_LOG_ROOT (
  set "LOGBASE=%SST_ACCEPTANCE_LOG_ROOT%"
) else (
  set "LOGBASE=%WB%\10_docs\framework_release_acceptance"
)
set "LOGDIR=%LOGBASE%\v1.1.2_RC2_%RANDOM%_%RANDOM%"
if exist "%LOGDIR%" (echo [RC2] ERROR: Evidence directory already exists. & exit /b 2)
mkdir "%LOGDIR%" || exit /b 2
set "EXIT_CODE=0"
pushd "%FW%" || exit /b 2

echo.
echo ================================================================
echo [RC2] Starting complete GPU acceptance; no physical SST claims
echo [RC2] Framework: "%FW%"
echo [RC2] Dataset:   "%DATASET%"
echo [RC2] Evidence:  "%LOGDIR%"
echo ================================================================

REM Phase 01: CUDA environment. Direct ensure writes activation only on PASS.
set "SST_PYTHON="
call %BOOTPY% -u "%FW%\tools\acceptance_stage.py" --name 01_CUDA_ENV --log "%LOGDIR%\01_CUDA_ENV.log" -- %BOOTPY% "%FW%\tools\gpu_env.py" ensure --provider cuda --workbench "%WB%" --activation "%LOGDIR%\cuda_activate.cmd"
if errorlevel 1 goto ABORT
if not exist "%LOGDIR%\cuda_activate.cmd" goto ABORT
call "%LOGDIR%\cuda_activate.cmd"
if errorlevel 1 goto ABORT
if not defined SST_PYTHON goto ABORT
if not exist "%SST_PYTHON%" goto ABORT

REM Phase 02: Full regression suite under verified CUDA Python.
call %BOOTPY% -u "%FW%\tools\acceptance_stage.py" --name 02_CUDA_TESTS --log "%LOGDIR%\02_CUDA_TESTS.log" -- "%SST_PYTHON%" -m pytest -q tests
if errorlevel 1 goto ABORT

REM Phase 03: NVIDIA CUDA native FP64. This inner runner executes A999 FREEZE and FULL.
call %BOOTPY% -u "%FW%\tools\acceptance_stage.py" --name 03_CUDA_FP64 --log "%LOGDIR%\03_CUDA_FP64.log" -- cmd.exe /d /c call "%FW%\tools\run_a999_precision_validation.cmd" "%DATASET%" cuda float64
if errorlevel 1 goto ABORT

REM Phase 04: NVIDIA CUDA native DD32. Never accept FP32 fallback.
call %BOOTPY% -u "%FW%\tools\acceptance_stage.py" --name 04_CUDA_DD32 --log "%LOGDIR%\04_CUDA_DD32.log" -- cmd.exe /d /c call "%FW%\tools\run_a999_precision_validation.cmd" "%DATASET%" cuda dd32
if errorlevel 1 goto ABORT

REM Phase 05: Intel environment must be reselected (Python 3.14, XPU torch).
set "SST_PYTHON="
set "SST_GPU_LANE="
set "SST_GPU_ENV_VERIFIED="
call %BOOTPY% -u "%FW%\tools\acceptance_stage.py" --name 05_INTEL_ENV --log "%LOGDIR%\05_INTEL_ENV.log" -- %BOOTPY% "%FW%\tools\gpu_env.py" ensure --provider intel --workbench "%WB%" --activation "%LOGDIR%\intel_activate.cmd"
if errorlevel 1 goto ABORT
if not exist "%LOGDIR%\intel_activate.cmd" goto ABORT
call "%LOGDIR%\intel_activate.cmd"
if errorlevel 1 goto ABORT
if not defined SST_PYTHON goto ABORT
if not exist "%SST_PYTHON%" goto ABORT

REM Phase 06: All regression tests under Intel Python/XPU environment.
call %BOOTPY% -u "%FW%\tools\acceptance_stage.py" --name 06_INTEL_TESTS --log "%LOGDIR%\06_INTEL_TESTS.log" -- "%SST_PYTHON%" -m pytest -q tests
if errorlevel 1 goto ABORT

REM Phase 07: Intel native SYCL DD32 A999, plus full audit and report.
call %BOOTPY% -u "%FW%\tools\acceptance_stage.py" --name 07_INTEL_DD32 --log "%LOGDIR%\07_INTEL_DD32.log" -- cmd.exe /d /c call "%FW%\tools\run_a999_precision_validation.cmd" "%DATASET%" intel dd32
if errorlevel 1 goto ABORT

goto FINISH
:ABORT
set "EXIT_CODE=1"
echo.
echo [RC2] BLOCKED: a mandatory stage failed. Skipping later stages.
echo [RC2] Inspect the newest *.log under "%LOGDIR%"
:FINISH
echo.
echo [RC2] Independently auditing stage receipts and A999 acceptance files...
call %BOOTPY% -u "%FW%\tools\acceptance_summary.py" --folder "%LOGDIR%"
if errorlevel 1 set "EXIT_CODE=1"
if "%EXIT_CODE%"=="0" (
  echo [RC2] COMPLETE: PASS_TECHNICAL_INTEGRATION_ONLY
) else (
  echo [RC2] NOT_CERTIFIED: see logs and summary
)
echo [RC2] Evidence directory: "%LOGDIR%"
popd
endlocal & exit /b %EXIT_CODE%
