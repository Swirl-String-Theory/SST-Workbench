@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
set "OUTPUT=..\A084-v0.1.3-outputs\ritz_cpu_n16_EXPLORATORY"
if exist "%OUTPUT%" exit /b 2
python scripts\g3g4_screen.py --config configs\g3g4_cpu_smoke_n16.json --output "%OUTPUT%" --ritz-diagnostic
if errorlevel 1 exit /b 1
echo Frozen-base Ritz eigenvalues CANNOT certify G4 or Floquet periodicity.
