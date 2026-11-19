@echo off
REM Standalone instance: auto GPU env bootstrap using frozen runtime manager.
REM No source changes or installation within the scientific instance.
call "%~dp0_sst_runtime\tools\setup_gpu_env.cmd" auto "%~dp0"
exit /b %ERRORLEVEL%
