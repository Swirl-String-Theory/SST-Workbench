@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo [A083] Run install_requirements.cmd first. & exit /b 3)
set "PYTHONPATH=%CD%;%CD%\_sst_runtime;%PYTHONPATH%"
".venv\Scripts\python.exe" -m experiment.experimental_validation score --calibration ..\A083-v0.3.1-outputs\experimental\study_001\calibration\CALIBRATION.json --design experimental\intake\trial_design.csv --predictions ..\A083-v0.3.1-outputs\experimental\study_001\predictions\PREDICTIONS.json --commitment ..\A083-v0.3.1-outputs\experimental\study_001\predictions\PREDICTION_COMMITMENT.json --heldout experimental\intake\heldout_trajectories.csv --study-manifest experimental\intake\study_manifest.json --out ..\A083-v0.3.1-outputs\experimental\study_001\score
exit /b %ERRORLEVEL%
