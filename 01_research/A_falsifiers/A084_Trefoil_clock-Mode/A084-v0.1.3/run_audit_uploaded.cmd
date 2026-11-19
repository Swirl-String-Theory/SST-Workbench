@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
 echo Usage: run_audit_uploaded.cmd "C:\path\A084-v0.1.0_outputs.zip"
 exit /b 2
)
set "OUT=..\A084-v0.1.2-outputs\audit_legacy_%RANDOM%"
if defined SST_APP07_ROOT (
 python scripts\audit_and_report.py --input "%~1" --output-dir "%OUT%" --app07-root "%SST_APP07_ROOT%" --app07-engine pdflatex
) else (
 python scripts\audit_and_report.py --input "%~1" --output-dir "%OUT%"
)
exit /b %errorlevel%
