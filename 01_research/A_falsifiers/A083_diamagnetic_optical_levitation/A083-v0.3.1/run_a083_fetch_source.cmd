@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if "%~1"=="" (
 echo Usage: run_a083_fetch_source.cmd SOURCE_ID [--allow-large]
 exit /b 2
)
if exist ".venv\Scripts\python.exe" (set "PY=%CD%\.venv\Scripts\python.exe") else (set "PY=python")
set "PYTHONPATH=%CD%;%CD%\_sst_runtime;%PYTHONPATH%"
"%PY%" -m experiment.literature_import fetch "%~1" --out "..\A083-v0.3.1-outputs\literature\downloads" %2
exit /b %ERRORLEVEL%
