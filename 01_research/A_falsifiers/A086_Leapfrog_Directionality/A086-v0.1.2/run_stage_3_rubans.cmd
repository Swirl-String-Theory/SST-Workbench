@echo off
setlocal
cd /d "%~dp0"
if not defined SST_RUBAN_TREFOIL_XYZ (
  echo [BLOCKED] SST_RUBAN_TREFOIL_XYZ must point to real Ruban Nx3 XYZ/CSV centerline.
  exit /b 4
)
if not defined SST_EULER_GENERATOR (echo [BLOCKED] SST_EULER_GENERATOR is not defined & exit /b 4)
if not defined SST_FRAMEWORK_ROOT (echo [BLOCKED] SST_FRAMEWORK_ROOT is not defined & exit /b 4)
echo [A086-v0.1.2] Starting trefoil_n-3
python main.py --family "trefoil_n-3" --lane both --grid 128 --box 7.0 --core 0.22 --time 0.035 --dt 0.001 --execute %*
if errorlevel 1 exit /b %errorlevel%
echo [A086-v0.1.2] Starting trefoil_n0
python main.py --family "trefoil_n0" --lane both --grid 128 --box 7.0 --core 0.22 --time 0.035 --dt 0.001 --execute %*
if errorlevel 1 exit /b %errorlevel%
echo [A086-v0.1.2] Starting trefoil_n+3
python main.py --family "trefoil_n+3" --lane both --grid 128 --box 7.0 --core 0.22 --time 0.035 --dt 0.001 --execute %*
if errorlevel 1 exit /b %errorlevel%
echo [A086-v0.1.2] Stage complete. Inspect each output ZIP and gate ledger.
exit /b 0
