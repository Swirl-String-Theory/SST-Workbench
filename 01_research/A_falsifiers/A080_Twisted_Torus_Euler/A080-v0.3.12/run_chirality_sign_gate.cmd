@echo off
setlocal
cd /d "%~dp0"
python "%~dp0run_chirality_sign_gate.py" %*
exit /b %errorlevel%
