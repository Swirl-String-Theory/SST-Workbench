@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if "%~2"=="" (
 echo Usage: run_a083_literature_ingest.cmd SOURCE_ID "C:\path\to\raw_file.lvm"
 exit /b 2
)
if exist ".venv\Scripts\python.exe" (set "PY=%CD%\.venv\Scripts\python.exe") else (set "PY=python")
set "PYTHONPATH=%CD%;%CD%\_sst_runtime;%PYTHONPATH%"
"%PY%" -m experiment.literature_import ingest "%~1" "%~2" --out "..\A083-v0.3.1-outputs\literature\registered_raw"
exit /b %ERRORLEVEL%
