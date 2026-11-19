@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
python scripts\g3g4_memory_plan.py --ram-gib 8 --gpu-gib 10
if errorlevel 1 exit /b 1
echo The native Intel DD32 solver is unchanged; blocked N256 remains blocked.
