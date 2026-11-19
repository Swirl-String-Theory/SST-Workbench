@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 15
set "MODE=%~1"
if not defined MODE set "MODE=BASIC"
REM Always use the interpreter selected by the active environment or SST_PYTHON.
REM FREEZE/VERIFY must not bootstrap GPU, install packages, or change frozen source.
if defined SST_PYTHON (
  if not exist "%SST_PYTHON%" (
    echo [A080] SST_PYTHON is set but not a valid file: "%SST_PYTHON%"
    exit /b 12
  )
  set "PY=%SST_PYTHON%"
) else if defined VIRTUAL_ENV (
  set "PY=%VIRTUAL_ENV%\Scripts\python.exe"
) else if exist ".venv\Scripts\python.exe" (
  set "PY=.venv\Scripts\python.exe"
) else (
  set "PY=python"
)
if /I "%MODE%"=="EULER_CHECK" (
  "%PY%" verify_euler_generator.py
  exit /b
)
if /I "%MODE%"=="EULER_API_CHECK" (
  "%PY%" -m experiment.euler_generator_bridge
  exit /b
)
if /I "%MODE%"=="VERIFY" (
  "%PY%" verify_selfcontained.py
  exit /b
)
REM No automatic GPU environment bootstrap: previous version incorrectly quoted
REM instance directory ending in backslash, causing WinError 22 before FREEZE.
set "PYTHONPATH=%CD%;%PYTHONPATH%"
"%PY%" -u progress_supervisor.py "%MODE%"
exit /b %ERRORLEVEL%
