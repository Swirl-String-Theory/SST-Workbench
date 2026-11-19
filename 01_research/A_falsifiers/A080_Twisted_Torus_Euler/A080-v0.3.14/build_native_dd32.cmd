@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 15
where icx-cl >nul 2>nul
if errorlevel 1 (
  where icx >nul 2>nul
  if errorlevel 1 (
    echo [A080] Intel oneAPI DPC++ compiler not found. Call setvars.bat in this CMD session.
    exit /b 3
  )
)
python -u build_native_sycl_dd32.py %*
exit /b %ERRORLEVEL%
