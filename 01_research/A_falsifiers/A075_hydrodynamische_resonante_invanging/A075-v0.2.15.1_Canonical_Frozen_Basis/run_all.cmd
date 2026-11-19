@echo off
setlocal
cd /d "%~dp0"
if /I "%~1"=="SELFTEST" goto TEST
if /I "%~1"=="VERIFY" goto VERIFY
if /I "%~1"=="BASIS_VERIFY" goto BASIS
if /I "%~1"=="EULER_VERIFY" goto EULER
if /I "%~1"=="FRAMEWORK_STAGE" goto STAGE
if /I "%~1"=="PILOT" goto PILOT
if /I "%~1"=="APP07_REPORT" goto APP07
if /I "%~1"=="GPU_CUDA_FP64" goto CUDA
if /I "%~1"=="LANE_STATUS" goto LANE
 echo A075-v0.2.15.1 commands: SELFTEST VERIFY BASIS_VERIFY EULER_VERIFY FRAMEWORK_STAGE PILOT APP07_REPORT GPU_CUDA_FP64 LANE_STATUS
exit /b 2
:TEST
python -m pytest -q tests
exit /b %ERRORLEVEL%
:VERIFY
python tools\verify_source_package.py
if errorlevel 1 exit /b %ERRORLEVEL%
python tools\canonical_basis.py BASIS_VERIFY
exit /b %ERRORLEVEL%
:BASIS
python tools\canonical_basis.py BASIS_VERIFY
exit /b %ERRORLEVEL%
:EULER
if "%~2"=="" (
 python tools\canonical_basis.py EULER_VERIFY
) else (
 python tools\canonical_basis.py EULER_VERIFY --euler-root "%~2"
)
exit /b %ERRORLEVEL%
:STAGE
if "%~2"=="" (echo Provide a NEW full target directory & exit /b 2)
python tools\canonical_basis.py FRAMEWORK_STAGE --target "%~2"
exit /b %ERRORLEVEL%
:PILOT
python -m ruban_equilibrium.diagnose_krylov_v0215 %*
exit /b %ERRORLEVEL%
:APP07
if "%~2"=="" (echo Provide a run output directory & exit /b 2)
python tools\build_app07_contract.py --run-dir "%~2"
if errorlevel 1 exit /b %ERRORLEVEL%
python tools\render_app07_v0215.py --run-dir "%~2"
exit /b %ERRORLEVEL%
:CUDA
python tools\cuda_fp64_parity.py %*
exit /b %ERRORLEVEL%
:LANE
python tools\canonical_basis.py LANE_STATUS
exit /b %ERRORLEVEL%
