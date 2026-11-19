@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not defined SST_EULER_GENERATOR (
  echo ERROR: Set SST_EULER_GENERATOR to EulerTrajectoryResolutionGenerator_v0.4.0
  exit /b 3
)
if not defined SST_A075_ROOT (
  echo ERROR: Set SST_A075_ROOT to your pinned A075 source/version
  exit /b 3
)
python -m pytest -q tests
if errorlevel 1 exit /b %errorlevel%
set "GPU=arc"
if not "%~1"=="" set "GPU=%~1"
python -m src.workflow --gpu %GPU% --generator "%SST_EULER_GENERATOR%" --a075 "%SST_A075_ROOT%"
exit /b %errorlevel%
