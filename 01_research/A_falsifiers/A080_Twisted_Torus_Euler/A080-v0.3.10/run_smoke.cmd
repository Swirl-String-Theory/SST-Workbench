@echo off
setlocal
cd /d "%~dp0"
python -m pytest -q tests_a080 || exit /b 1
python run_science.py --config configs\smoke.json --label smoke --output-parent .. || exit /b 1
echo SMOKE_COMPLETED_DIAGNOSTIC_ONLY. Not a certified Framework FULL run.
