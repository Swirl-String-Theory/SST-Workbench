@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
python -m pytest -q tests
if errorlevel 1 exit /b 1
set "OUTPUT=..\A084-v0.1.3-outputs\g3g4_cpu_smoke_n16"
if exist "%OUTPUT%" (
 echo Refusing to overwrite existing output: %OUTPUT%
 exit /b 2
)
python scripts\g3g4_screen.py --config configs\g3g4_cpu_smoke_n16.json --output "%OUTPUT%"
if errorlevel 1 exit /b 1
echo G3/G4 screening only; no GPU or eigenmode certification was performed.
