@echo off
REM OPTIONAL: manually prepare accelerator Python environment using the EMBEDDED runtime.
REM Do not use %%~dp0 as a quoted CLI argument (trailing backslash/quote issue).
set "A080_INSTANCE=%~dp0."
call "%~dp0_sst_runtime\tools\setup_gpu_env.cmd" auto "%A080_INSTANCE%"
exit /b %ERRORLEVEL%
