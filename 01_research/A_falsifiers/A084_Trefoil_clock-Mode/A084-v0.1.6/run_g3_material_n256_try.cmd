@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
echo A084 v0.1.5 - N256 REAL allocation only, estimated GB is ADVISORY.
python scripts\run_n256_actual.py --mode cpu-material
set "RC=%ERRORLEVEL%"
echo.
echo A084 N256 run finished with exit code %RC%.
exit /b %RC%
