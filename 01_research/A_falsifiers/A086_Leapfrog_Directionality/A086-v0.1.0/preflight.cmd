@echo off
setlocal
cd /d "%~dp0"
python main.py --preflight-only --lane both %*
exit /b %errorlevel%
