@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
python scripts\plan_material_memory.py --cpu-cap-gib 4 --gpu-cap-gib 10
exit /b %ERRORLEVEL%
