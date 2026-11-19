@echo off
setlocal
cd /d "%~dp0"
REM WARNING: N208 FP64 CPU is computationally heavy; use run_all.cmd first.
call run_cpu_qualification_auto.cmd
exit /b %errorlevel%
