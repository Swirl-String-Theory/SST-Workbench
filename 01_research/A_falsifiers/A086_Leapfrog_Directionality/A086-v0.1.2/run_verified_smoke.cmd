@echo off
setlocal
cd /d "%~dp0"
if not defined SST_EULER_GENERATOR (echo [BLOCKED] SST_EULER_GENERATOR not set & exit /b 4)
if not defined SST_FRAMEWORK_ROOT (echo [BLOCKED] SST_FRAMEWORK_ROOT not set & exit /b 4)
echo [A086-v0.1.2] Source-verified small CPU smoke: NOT physics certification
python main.py --family "unknot_n0" --lane cpu --grid 16 --box 7.0 --core 0.38 --time 0.008 --dt 0.004 %*
exit /b %errorlevel%
