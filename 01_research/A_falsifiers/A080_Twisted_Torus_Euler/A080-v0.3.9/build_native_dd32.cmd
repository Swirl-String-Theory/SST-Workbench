@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 15
where icx >nul 2>nul
if errorlevel 1 (
  where icpx >nul 2>nul
  if errorlevel 1 (
    echo [A080] Intel oneAPI DPC++ compiler not found.
    echo Open Intel oneAPI command prompt, or call Intel setvars.bat before running this command.
    exit /b 3
  )
)
python -u build_native_sycl_dd32.py %*
exit /b %ERRORLEVEL%
