@echo off
setlocal EnableExtensions
rem Create-only: does NOT overwrite an existing A076-v0.3.0 and does NOT freeze/run.
if not defined SST_WORKBENCH_ROOT set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
if not defined SST_PYTHON set "SST_PYTHON=%SST_WORKBENCH_ROOT%\.venv\Scripts\python.exe"
set "FRAMEWORK=%SST_WORKBENCH_ROOT%\06_templates\SST_Falsifier_Framework\SST_Falsifier_Framework_v1.1.0_RC2"
set "DEST=%SST_WORKBENCH_ROOT%\01_research\A_falsifiers\A076_finite_core_spectral_abc\A076-v0.3.0"
if not exist "%SST_PYTHON%" (
  echo [A076] Python missing: "%SST_PYTHON%"
  exit /b 2
)
if not exist "%FRAMEWORK%\tools\new_falsifier.py" (
  echo [A076] Framework 1.1.0 RC2 missing: "%FRAMEWORK%"
  exit /b 2
)
if exist "%DEST%" (
  echo [A076] CREATE-ONLY refusal: already exists "%DEST%"
  exit /b 3
)
"%SST_PYTHON%" "%~dp0create_instance.py" --framework "%FRAMEWORK%" --catalog-id A076 --version v0.3.0 --destination "%DEST%"
exit /b %errorlevel%
