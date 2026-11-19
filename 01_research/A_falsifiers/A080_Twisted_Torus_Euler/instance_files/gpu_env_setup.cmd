@echo off
REM Repair for Windows: %~dp0 has a terminal backslash; an argument ending in
REM \" can escape its closing quote in the Windows C runtime argv parser.
REM The final dot makes a valid directory path without a trailing backslash.
REM Do not setlocal here: the embedded setup script must export SST_PYTHON.
call "%~dp0_sst_runtime\tools\setup_gpu_env.cmd" auto "%~dp0."
exit /b %ERRORLEVEL%
