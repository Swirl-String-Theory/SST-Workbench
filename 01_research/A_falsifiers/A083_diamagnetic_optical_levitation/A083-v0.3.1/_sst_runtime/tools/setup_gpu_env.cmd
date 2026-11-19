@echo off
REM Run as: call tools\setup_gpu_env.cmd [intel|cuda|auto] [instance_path]
REM Reuse verified existing lane; otherwise create a separate Workbench venv.
REM This script deliberately does not SETLOCAL; SST_PYTHON is exported to caller.
if defined SST_PYTHON (
  if not exist "%SST_PYTHON%" (echo [SST][GPU_ENV] Explicit SST_PYTHON missing & exit /b 2)
  echo [SST][GPU_ENV] Existing SST_PYTHON override retained; GPU kernel preflight remains mandatory.
  exit /b 0
)
set "_SST_SEL=%TEMP%\sst_gpu_env_%RANDOM%_%RANDOM%.cmd"
set "_SST_LANE=%~1"
if "%_SST_LANE%"=="" set "_SST_LANE=auto"
set "_SST_INSTANCE=%~2"
if "%_SST_INSTANCE%"=="" set "_SST_INSTANCE=%CD%"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 "%~dp0gpu_env.py" ensure --provider "%_SST_LANE%" --instance "%_SST_INSTANCE%" --activation "%_SST_SEL%"
) else (
  python "%~dp0gpu_env.py" ensure --provider "%_SST_LANE%" --instance "%_SST_INSTANCE%" --activation "%_SST_SEL%"
)
if errorlevel 1 (
  if exist "%_SST_SEL%" del /q "%_SST_SEL%" >nul 2>nul
  exit /b 2
)
if not exist "%_SST_SEL%" (echo [SST][GPU_ENV] Missing activation receipt & exit /b 2)
call "%_SST_SEL%"
set "_SST_RETURN=%ERRORLEVEL%"
del /q "%_SST_SEL%" >nul 2>nul
exit /b %_SST_RETURN%
