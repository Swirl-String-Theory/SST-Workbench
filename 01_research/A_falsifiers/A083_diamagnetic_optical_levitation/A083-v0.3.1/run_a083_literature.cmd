@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (set "PY=%CD%\.venv\Scripts\python.exe") else (set "PY=python")
set "PYTHONPATH=%CD%;%CD%\_sst_runtime;%PYTHONPATH%"
"%PY%" -m experiment.literature_import audit --out "..\A083-v0.3.1-outputs\literature\runs"
exit /b %ERRORLEVEL%
