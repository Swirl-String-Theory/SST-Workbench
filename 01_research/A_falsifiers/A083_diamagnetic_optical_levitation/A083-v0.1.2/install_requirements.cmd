@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if defined SST_PYTHON (
  set "BOOTSTRAP_PY=%SST_PYTHON%"
) else (
  set "BOOTSTRAP_PY=python"
)
where "%BOOTSTRAP_PY%" >nul 2>&1
if errorlevel 1 if not exist "%BOOTSTRAP_PY%" (
  echo [A083] ERROR: Python not found: %BOOTSTRAP_PY%
  echo [A083] Install a supported 64-bit Python, or set SST_PYTHON to python.exe.
  exit /b 10
)
if not exist ".venv\Scripts\python.exe" (
  echo [A083] Creating isolated .venv ...
  "%BOOTSTRAP_PY%" -m venv .venv
  if errorlevel 1 exit /b 11
)
set "PIP_PY=%CD%\.venv\Scripts\python.exe"
"%PIP_PY%" -m pip install --upgrade pip
if errorlevel 1 exit /b 12
"%PIP_PY%" -m pip install -r requirements.txt
if errorlevel 1 exit /b 13
"%PIP_PY%" -c "from framework_bootstrap import resolve_framework_root; print('[A083] Embedded Framework verified:', resolve_framework_root())"
if errorlevel 1 exit /b 14
echo [A083] Installation and Framework integrity: PASS.
echo [A083] Next: run_a083_reference.cmd
exit /b 0
