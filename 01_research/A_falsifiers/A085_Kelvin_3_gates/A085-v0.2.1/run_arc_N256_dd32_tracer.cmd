@echo off
REM A085-v0.2.1: Intel Arc N=256, estimate-only VRAM warning.
REM DD32 applies ONLY to compensated tracer positions; Euler FFT/RHS is FP32/complex64.
REM Requires configured SST_EULER_GENERATOR, SST_A075_ROOT and SST_PYTHON environment.
setlocal EnableExtensions
cd /d "%~dp0"
call "%~dp0run_all.cmd" RUN_ARC --grid 256 --time 0.004 --dt 0.001 --box 10 --core 0.42 --cutoff-k 4 --snapshots 3 %*
exit /b %ERRORLEVEL%
