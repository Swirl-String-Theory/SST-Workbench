@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src;%CD%"
echo A084 v0.1.6 N256: coarse dt only. Resume later with run_kelvin_n256_resume.cmd.
python scripts\kelvin_campaign.py --config configs\kelvin_n256.json --max-level dt
exit /b %ERRORLEVEL%
