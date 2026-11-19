@echo off
setlocal
cd /d "%~dp0"
if not defined SST_EULER_GENERATOR (echo [BLOCKED] SST_EULER_GENERATOR is not defined & exit /b 4)
if not defined SST_FRAMEWORK_ROOT (echo [BLOCKED] SST_FRAMEWORK_ROOT is not defined & exit /b 4)
echo [A086-v0.1.2] Starting unknot_n+1
python main.py --family "unknot_n+1" --lane both --grid 128 --box 7.0 --core 0.22 --time 0.035 --dt 0.001 --execute %*
if errorlevel 1 exit /b %errorlevel%
echo [A086-v0.1.2] Starting unknot_n-1
python main.py --family "unknot_n-1" --lane both --grid 128 --box 7.0 --core 0.22 --time 0.035 --dt 0.001 --execute %*
if errorlevel 1 exit /b %errorlevel%
echo [A086-v0.1.2] Stage complete. Inspect each output ZIP and gate ledger.
exit /b 0
