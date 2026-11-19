@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
python scripts\g3_material_tracker.py --config configs\g3_material_cpu_n16.json
set "RC=%ERRORLEVEL%"
echo G3 material tracker exit code: %RC%
exit /b %RC%
