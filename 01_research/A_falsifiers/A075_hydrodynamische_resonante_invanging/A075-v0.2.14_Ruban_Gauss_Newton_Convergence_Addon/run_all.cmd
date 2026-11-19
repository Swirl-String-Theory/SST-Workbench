@echo off
setlocal
cd /d "%~dp0"
if /I "%~1"=="SELFTEST" goto SELFTEST
if /I "%~1"=="VERIFY" goto VERIFY
if /I "%~1"=="REOPTIMIZE" goto REOPTIMIZE
echo Usage: run_all.cmd SELFTEST ^| VERIFY ^| REOPTIMIZE --n-levels 1280,1536,2048 ...
exit /b 2
:SELFTEST
python -m pytest -q tests
exit /b %ERRORLEVEL%
:VERIFY
python tools\verify_source_package.py
if errorlevel 1 exit /b %ERRORLEVEL%
python -m ruban_equilibrium.reoptimize_v0214 VERIFY
exit /b %ERRORLEVEL%
:REOPTIMIZE
python -m ruban_equilibrium.reoptimize_v0214 %*
exit /b %ERRORLEVEL%
