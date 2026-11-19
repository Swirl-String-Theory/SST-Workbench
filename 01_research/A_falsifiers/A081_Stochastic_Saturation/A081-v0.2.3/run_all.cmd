@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not defined A081_OUTPUT_BASE set "A081_OUTPUT_BASE=%~dp0..\A081-v0.2.3_outputs"
rem Solver staging stays short: default TEMP\a081w; optionally set A081_WORK_BASE.
set "GPU=%~1"
if "%GPU%"=="" set "GPU=arc"
set "SUITE=%~2"
if "%SUITE%"=="" set "SUITE=smoke"
if /I not "%GPU%"=="arc" if /I not "%GPU%"=="cuda" (
 echo ERROR: GPU must be arc or cuda
 exit /b 2
)
if /I not "%SUITE%"=="smoke" if /I not "%SUITE%"=="convergence" if /I not "%SUITE%"=="qualification" (
 echo ERROR: suite must be smoke, convergence or qualification
 exit /b 2
)
python -m pytest -q tests
if errorlevel 1 exit /b 2
set "COST="
if /I "%~3"=="CONFIRM" set "COST=--confirm-cost"
rem Optional fourth argument: previous ZIP for hash-verified resume.
if not "%~4"=="" (
  python -m src.workflow --gpu "%GPU%" --suite "%SUITE%" %COST% --resume-from "%~4"
) else (
  python -m src.workflow --gpu "%GPU%" --suite "%SUITE%" %COST%
)
exit /b %errorlevel%
