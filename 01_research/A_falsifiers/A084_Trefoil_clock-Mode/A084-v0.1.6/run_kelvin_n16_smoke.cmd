@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src;%CD%"
echo A084 v0.1.6 N16 software smoke only - not a scientific Kelvin gate.
python scripts\kelvin_campaign.py --config configs\kelvin_n16_smoke.json --max-level dt_quarter
exit /b %ERRORLEVEL%
