@echo off
setlocal EnableExtensions DisableDelayedExpansion
REM A076-v0.3.0 follow-up runner. No protocol/source changes.
REM Modes: DIAG, AUDIT [BLIND_ZIP], FULL_GPU, HELP
if not defined SST_WORKBENCH_ROOT set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
set "INSTANCE=%SST_WORKBENCH_ROOT%\01_research\A_falsifiers\A076_finite_core_spectral_abc\A076-v0.3.0"
set "SCRIPT_DIR=%~dp0"
if /I "%~1"=="DIAG" goto DIAG
if /I "%~1"=="AUDIT" goto AUDIT
if /I "%~1"=="FULL_GPU" goto FULL_GPU
if /I "%~1"=="HELP" goto HELP
if "%~1"=="" goto HELP
echo [ERROR] Unknown mode: %~1
exit /b 2

:HELP
echo.
echo A076-v0.3.0 next actions, safe for frozen campaigns
 echo.
echo   A076_NEXT_STEPS.cmd DIAG
 echo       Probe Python 3.14/3.13 and real Intel Arc XPU availability.
echo   A076_NEXT_STEPS.cmd AUDIT [full-path-to-BLIND.zip]
 echo       Verify archive hash, file manifests, gate statuses, no run.
echo   A076_NEXT_STEPS.cmd FULL_GPU
 echo       ONLY when SST_PYTHON is explicitly set and XPU passes.
echo.
echo Suggested commands:
echo   call A076_NEXT_STEPS.cmd DIAG
 echo   call A076_NEXT_STEPS.cmd AUDIT
 echo   set "SST_PYTHON=C:\Program Files\Python313\python.exe"
 echo   call A076_NEXT_STEPS.cmd FULL_GPU
 echo.
echo Warning: FULL_GPU creates a new run and archives existing outputs,
echo but never changes the frozen scientific protocol or modifies older runs.
exit /b 0

:DIAG
echo [A076] Python/Intel Arc environment diagnosis. Read only.
where py 2>nul
if not errorlevel 1 py -0p
if defined SST_PYTHON (
 if exist "%SST_PYTHON%" (
   echo.
   echo [A076] User-selected SST_PYTHON: "%SST_PYTHON%"
   "%SST_PYTHON%" "%SCRIPT_DIR%env_probe.py"
 ) else (
   echo [WARN] SST_PYTHON does not exist: "%SST_PYTHON%"
 )
)
if exist "%SST_WORKBENCH_ROOT%\.venv\Scripts\python.exe" (
 echo.
 echo [A076] Workbench .venv:
 "%SST_WORKBENCH_ROOT%\.venv\Scripts\python.exe" "%SCRIPT_DIR%env_probe.py"
)
if exist "C:\Program Files\Python313\python.exe" (
 echo.
 echo [A076] Python 3.13 installation:
 "C:\Program Files\Python313\python.exe" "%SCRIPT_DIR%env_probe.py"
)
if exist "C:\Program Files\Python314\python.exe" (
 echo.
 echo [A076] Python 3.14 installation:
 "C:\Program Files\Python314\python.exe" "%SCRIPT_DIR%env_probe.py"
)
echo.
echo [A076] DIAG finished. Choose the interpreter that shows xpu_test=PASS.
exit /b 0

:AUDIT
if not exist "%INSTANCE%" (
 echo [ERROR] A076 instance not found: "%INSTANCE%"
 exit /b 3
)
if defined SST_PYTHON (
 set "PY=%SST_PYTHON%"
) else if exist "%SST_WORKBENCH_ROOT%\.venv\Scripts\python.exe" (
 set "PY=%SST_WORKBENCH_ROOT%\.venv\Scripts\python.exe"
) else (
 set "PY=python"
)
if not "%~2"=="" (
 "%PY%" "%SCRIPT_DIR%audit_outputs.py" --zip "%~2"
) else (
 "%PY%" "%SCRIPT_DIR%audit_outputs.py" --instance "%INSTANCE%"
)
exit /b %errorlevel%

:FULL_GPU
if not exist "%INSTANCE%\run_all.cmd" (
 echo [ERROR] Cannot find installed A076-v0.3.0 run_all.cmd
 exit /b 3
)
if not defined SST_PYTHON (
 echo [STOP] Set SST_PYTHON explicitly to a Python interpreter with Intel XPU.
 echo Example: set "SST_PYTHON=C:\Program Files\Python313\python.exe"
 exit /b 4
)
if not exist "%SST_PYTHON%" (
 echo [STOP] Interpreter not found: "%SST_PYTHON%"
 exit /b 4
)
echo [A076] Checking interpreter and ACTUAL XPU computation...
"%SST_PYTHON%" "%SCRIPT_DIR%env_probe.py" --require-xpu
if errorlevel 1 (
 echo [STOP] GPU not ready. FULL will NOT be started.
 exit /b 5
)
echo [A076] XPU available. Preflighting A076 native module in this Python ABI...
pushd "%INSTANCE%"
call run_all.cmd BACKEND_PREFLIGHT
if errorlevel 1 (
  echo [STOP] Backend preflight failed. FULL will NOT be started.
  popd
  exit /b 6
)
echo.
echo [A076] Starting a NEW frozen-protocol FULL run (previous outputs archived).
call run_all.cmd FULL
set "RESULT=%errorlevel%"
popd
if not "%RESULT%"=="0" (
 echo [ERROR] FULL returned code %RESULT%. Check its diagnostics and existing evidence.
 exit /b %RESULT%
)
echo.
echo [A076] Full run finished. Checking newest archive and G19 evidence.
if exist "%SST_WORKBENCH_ROOT%\.venv\Scripts\python.exe" (
 "%SST_WORKBENCH_ROOT%\.venv\Scripts\python.exe" "%SCRIPT_DIR%audit_outputs.py" --instance "%INSTANCE%"
) else (
 "%SST_PYTHON%" "%SCRIPT_DIR%audit_outputs.py" --instance "%INSTANCE%"
)
exit /b %errorlevel%
