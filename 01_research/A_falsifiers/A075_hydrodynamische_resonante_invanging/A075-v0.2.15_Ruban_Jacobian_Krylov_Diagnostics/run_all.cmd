@echo off
setlocal
cd /d "%~dp0"
if /I "%~1"=="SELFTEST" goto SELFTEST
if /I "%~1"=="VERIFY" goto VERIFY
if /I "%~1"=="PILOT" goto PILOT
if /I "%~1"=="FRAMEWORK_PREFLIGHT" goto FW
if /I "%~1"=="APP07_REPORT" goto APP07
 echo A075-v0.2.15 commands:
 echo   SELFTEST
 echo   VERIFY
 echo   PILOT --n 1280 --run-id UNIQUE --restart 80 --cycles 3 --max-newton 3 --max-krylov-seconds 45 --allow-expensive
 echo   FRAMEWORK_PREFLIGHT "C:\path\SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV"
 echo   APP07_REPORT "C:\path\to\run-output"
exit /b 2
:SELFTEST
python -m pytest -q tests
exit /b %ERRORLEVEL%
:VERIFY
python tools\verify_source_package.py
if errorlevel 1 exit /b %ERRORLEVEL%
python -m ruban_equilibrium.diagnose_krylov_v0215 SELFTEST_INPUT --n 1280
exit /b %ERRORLEVEL%
:PILOT
python -m ruban_equilibrium.diagnose_krylov_v0215 %*
exit /b %ERRORLEVEL%
:FW
shift
python tools\framework_112_bridge.py PREFLIGHT --framework-root "%~1"
exit /b %ERRORLEVEL%
:APP07
shift
python tools\build_app07_contract.py --run-dir "%~1"
if errorlevel 1 exit /b %ERRORLEVEL%
python tools\render_app07_v0215.py --run-dir "%~1"
exit /b %ERRORLEVEL%
