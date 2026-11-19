@echo off
setlocal
cd /d "%~dp0"
python -m pytest -q tests
if errorlevel 1 (
 echo.
 echo TESTS FAILED
 exit /b 1
)
echo ALL UNIT TESTS PASSED
