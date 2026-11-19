@echo off
setlocal
cd /d "%~dp0"
python main.py --pilot --family unknot_n0 --grid 16 --core 0.38 --time 0.012 --dt 0.004 --lane cpu %*
exit /b %errorlevel%
