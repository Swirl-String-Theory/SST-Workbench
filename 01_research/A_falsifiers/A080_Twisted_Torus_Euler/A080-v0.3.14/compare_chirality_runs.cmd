@echo off
setlocal
cd /d "%~dp0"
python "%~dp0compare_chirality_runs.py" %*
exit /b %errorlevel%
