@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "MANIFEST=%~dp0examples\formal_lean\SSTFormal_FV01_FV02C2_manifest.json"
set "STAMP=%RANDOM%%RANDOM%"
set "OUTPUT_ROOT=%~dp0..\app_07-v0.2.1-outputs"
if not exist "%OUTPUT_ROOT%" mkdir "%OUTPUT_ROOT%"
set "CONTRACT=%OUTPUT_ROOT%\SSTFormal_contract_%STAMP%.json"
set "OUT=%OUTPUT_ROOT%\SSTFormal_FV01_FV02C2_%STAMP%"
python -m app07 from-formal --manifest "%MANIFEST%" --contract "%CONTRACT%"
if errorlevel 1 exit /b 2
python -m app07 render --contract "%CONTRACT%" --out "%OUT%" --engine pdflatex
if errorlevel 1 exit /b 2
echo [SUCCESS] PDF: "%OUT%\report.pdf"
exit /b 0
