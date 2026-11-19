@echo off
setlocal
cd /d "%~dp0"
echo Create a complete research report from the included metadata-only example...
python -m euler_diagnoser --source "examples\input_report_only.zip" --out "Euler3D_Posthoc_Example_Report"
if errorlevel 1 (
 echo Check that MiKTeX or TeX Live (pdflatex) is installed.
 exit /b 1
)
echo PDF and LaTeX in Euler3D_Posthoc_Example_Report\
