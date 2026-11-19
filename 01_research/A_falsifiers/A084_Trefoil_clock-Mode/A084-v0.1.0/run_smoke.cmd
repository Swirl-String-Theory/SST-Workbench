@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
set "OUT=..\SST_TrefoilClockModes_v0.1.0-outputs"
if not exist "%OUT%" mkdir "%OUT%"
python -m pytest -q tests || exit /b 1
for %%C in (free plus minus) do (
  python -m trefoil_clock.runner --config configs\smoke_%%C.json --output "%OUT%\smoke_%%C" --backend cpu || exit /b 1
)
python -m trefoil_clock.report --inputs "%OUT%\smoke_free" "%OUT%\smoke_plus" "%OUT%\smoke_minus" --output "%OUT%" || exit /b 1
python scripts\pack_outputs.py --folder "%OUT%" || exit /b 1
echo Smoke complete. This is NOT scientific certification.
