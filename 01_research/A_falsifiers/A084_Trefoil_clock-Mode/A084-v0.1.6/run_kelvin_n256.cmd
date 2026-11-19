@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src;%CD%"
echo A084 v0.1.6 Kelvin N256: 8/16/32 material ring markers, dt/dt2/dt4, fixed final time.
echo CPU FP64; actual memory allocation determines execution; no estimated-RAM refusal.
echo No GPU tracker or G3/G4 science certification is claimed.
python scripts\kelvin_campaign.py --config configs\kelvin_n256.json --max-level dt_quarter
set "RC=%ERRORLEVEL%"
echo A084 Kelvin N256 campaign exit code %RC%
exit /b %RC%
