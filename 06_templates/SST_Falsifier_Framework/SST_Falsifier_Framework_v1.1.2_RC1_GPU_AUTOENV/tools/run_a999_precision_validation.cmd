@echo off
setlocal EnableExtensions
set "FW=%~dp0.."
if not defined SST_WORKBENCH_ROOT (echo ERROR: SST_WORKBENCH_ROOT missing& exit /b 2)
REM Without SST_PYTHON, auto-prepare or reuse the provider-specific GPU environment.
if "%~1"=="" (echo Usage: run_a999_precision_validation.cmd "E010 export" [intel^|cuda] [dd32^|float64]& exit /b 2)
if not exist "%~1\DATASET_MANIFEST.json" (echo ERROR: dataset manifest missing& exit /b 2)
set "PROVIDER=%~2"
if "%PROVIDER%"=="" set "PROVIDER=intel"
if /i not "%PROVIDER%"=="intel" if /i not "%PROVIDER%"=="cuda" (echo ERROR: provider invalid& exit /b 2)
set "PRECISION=%~3"
if "%PRECISION%"=="" (
 if /i "%PROVIDER%"=="cuda" (set "PRECISION=float64") else (set "PRECISION=dd32")
)
if /i not "%PRECISION%"=="float64" if /i not "%PRECISION%"=="dd32" (echo ERROR: precision invalid& exit /b 2)
if /i "%PROVIDER%"=="intel" if /i "%PRECISION%"=="float64" (echo ERROR: Intel Arc has no native FP64& exit /b 2)
if not defined SST_PYTHON (
  call "%FW%\tools\setup_gpu_env.cmd" "%PROVIDER%"
  if errorlevel 1 exit /b 12
)
set "DEST=%TEMP%\A999_FP64_v112_%PROVIDER%_%PRECISION%_%RANDOM%_%RANDOM%"
if exist "%DEST%" (echo ERROR: output exists& exit /b 2)
cd /d "%FW%"
echo [PRECISION] Running regression tests...
"%SST_PYTHON%" -m pytest -q tests
if errorlevel 1 exit /b 3
echo [PRECISION] Preparing A999 pinned E010 source, provider=%PROVIDER%, precision=%PRECISION% ...
"%SST_PYTHON%" "%FW%\tools\prepare_a999_e010.py" --dataset "%~1" --output "%DEST%" --gpu "%PROVIDER%" --precision "%PRECISION%"
if errorlevel 1 exit /b 4
echo [PRECISION] Native preflight...
call "%DEST%\run_all.cmd" BACKEND_PREFLIGHT
if errorlevel 1 exit /b 5
echo [PRECISION] FREEZE...
call "%DEST%\run_all.cmd" FREEZE
if errorlevel 1 exit /b 6
echo [PRECISION] FULL...
call "%DEST%\run_all.cmd" FULL
if errorlevel 1 exit /b 7
echo [PRECISION] Audit...
"%SST_PYTHON%" "%FW%\tools\verify_a999_release.py" --instance "%DEST%" --output "%DEST%.acceptance.json"
if errorlevel 1 exit /b 8
echo [PRECISION] PASS_TECHNICAL_INTEGRATION_ONLY
 echo [PRECISION] Instance: %DEST%
 echo [PRECISION] Acceptance: %DEST%.acceptance.json
exit /b 0
