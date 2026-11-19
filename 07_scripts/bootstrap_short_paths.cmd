@echo off
rem Create/verify machine-local C:\SST short-path junctions.
rem See 10_docs/migration/short_paths.md
setlocal EnableExtensions

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "WB_ROOT=%%~fI"

if not exist "%WB_ROOT%\.sst-workbench-root" (
  echo ERROR: not an SST-Workbench root: %WB_ROOT% 1>&2
  exit /b 1
)

where python >nul 2>&1
if errorlevel 1 (
  echo ERROR: python not on PATH 1>&2
  exit /b 1
)

echo bootstrap_short_paths: create
python "%SCRIPT_DIR%sst_short_paths.py" --root "%WB_ROOT%" create %*
if errorlevel 1 exit /b 1

echo bootstrap_short_paths: verify
python "%SCRIPT_DIR%sst_short_paths.py" --root "%WB_ROOT%" verify %*
if errorlevel 1 exit /b 1

echo bootstrap_short_paths: ok
exit /b 0
