@echo off
setlocal EnableExtensions
cd /d "%~dp0"
rem A081-v0.3.0 dual 3D Euler evolution; never silently replaces GPU with CPU.
for %%I in ("%~dp0..\..\..\..") do set "SST_WORKBENCH_ROOT=%%~fI"
if exist "%SST_WORKBENCH_ROOT%\SST_ENV.cmd" call "%SST_WORKBENCH_ROOT%\SST_ENV.cmd"
if not defined SST_EULER_GENERATOR set "SST_EULER_GENERATOR=%SST_WORKBENCH_ROOT%\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0"
if not defined SST_A075_ROOT set "SST_A075_ROOT=%SST_WORKBENCH_ROOT%\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.9"
if not defined A081_OUTPUT_BASE set "A081_OUTPUT_BASE=%~dp0..\A081-v0.3.0_outputs"
if not defined A081_WORK_BASE set "A081_WORK_BASE=C:\a081w"
set "GPU=%~1"
if "%GPU%"=="" set "GPU=arc"
set "SUITE=%~2"
if "%SUITE%"=="" set "SUITE=smoke"
if /I not "%GPU%"=="arc" if /I not "%GPU%"=="cuda" (
 echo ERROR: GPU must be arc or cuda.
 exit /b 2
)
if /I not "%SUITE%"=="smoke" if /I not "%SUITE%"=="pilot" if /I not "%SUITE%"=="qualification" if /I not "%SUITE%"=="interaction" (
 echo ERROR: suite must be smoke, pilot, qualification, interaction.
 exit /b 2
)
rem Run local tests first; no test PASS promotes physical validation.
python -m pytest -q tests
if errorlevel 1 exit /b 2
set "COST="
if /I "%~3"=="CONFIRM" set "COST=--confirm-cost"
if not "%~4"=="" (
 python -m src.finite_core_workflow --gpu "%GPU%" --suite "%SUITE%" %COST% --only "%~4"
) else (
 python -m src.finite_core_workflow --gpu "%GPU%" --suite "%SUITE%" %COST%
)
exit /b %errorlevel%
