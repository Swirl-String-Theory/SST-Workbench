@echo off
setlocal
cd /d "%~dp0"
if not defined SST_EULER_GENERATOR_ROOT (echo Set SST_EULER_GENERATOR_ROOT; exit /b 2)
if not defined SST_A075_SOURCE_ROOT (echo Set SST_A075_SOURCE_ROOT; exit /b 2)
python scripts\run_original_generator_baseline.py --generator-root "%SST_EULER_GENERATOR_ROOT%" --a075-root "%SST_A075_SOURCE_ROOT%" --output "..\SST_TrefoilClockModes_v0.1.0-outputs\upstream_v0.4.0_baseline_NOT_MODE.json"
