@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
if not defined SST_EULER_GENERATOR_ROOT (echo Set SST_EULER_GENERATOR_ROOT; exit /b 2)
if not defined SST_A075_SOURCE_ROOT (echo Set SST_A075_SOURCE_ROOT; exit /b 2)
set "OUT=..\SST_TrefoilClockModes_v0.1.0-outputs"
python -m trefoil_clock.runner --config configs\qualification_Ruban.json --output "%OUT%\qualified_cpu" --backend cpu --require-upstream || exit /b 1
REM Requires spatial, temporal, core, box ladders and real GPU reruns BEFORE any physical claim.
echo Gate 1 is only the beginning. Do not label this a certified eigenmode.
