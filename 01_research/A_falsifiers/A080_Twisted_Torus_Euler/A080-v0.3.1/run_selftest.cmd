@echo off
setlocal
cd /d "%~dp0"
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else (set "PY=python")
"%PY%" verify_selfcontained.py || exit /b 3
"%PY%" -m pytest -q tests_a080 || exit /b 3
"%PY%" run_science.py --config configs/smoke.json --label technical_smoke --output-parent ..
exit /b %errorlevel%
