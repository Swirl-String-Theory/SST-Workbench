@echo off
setlocal
cd /d "%~dp0"
if not exist outputs mkdir outputs
python -m unittest discover -s tests -v || exit /b 1
python src\emlf.py --config config.json --out outputs
exit /b %ERRORLEVEL%
