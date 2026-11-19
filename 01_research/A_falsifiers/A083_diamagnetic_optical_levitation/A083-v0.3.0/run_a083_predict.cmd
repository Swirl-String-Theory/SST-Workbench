@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo [A083] Run install_requirements.cmd first. & exit /b 3)
set "PYTHONPATH=%CD%;%CD%\_sst_runtime;%PYTHONPATH%"
".venv\Scripts\python.exe" -m experiment.experimental_validation predict --calibration ..\A083-v0.3.0-outputs\experimental\study_001\calibration\CALIBRATION.json --design experimental\intake\trial_design.csv --out ..\A083-v0.3.0-outputs\experimental\study_001\predictions
exit /b %ERRORLEVEL%
