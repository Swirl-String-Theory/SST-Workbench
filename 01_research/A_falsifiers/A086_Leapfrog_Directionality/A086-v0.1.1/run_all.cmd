@echo off
setlocal
cd /d "%~dp0"
if not defined SST_EULER_GENERATOR echo [A086] Set SST_EULER_GENERATOR to complete v0.4.0 source root.
if not defined SST_FRAMEWORK_ROOT echo [A086] Set SST_FRAMEWORK_ROOT to Framework v1.1.2 root.
python main.py --family all --lane both --grid 128 --box 7.0 --core 0.22 --time 0.035 --dt 0.001 --execute %*
exit /b %errorlevel%
