@echo off
REM A083 v0.1.4: Never pass a quoted instance argument ending in backslash.
REM %~dp0 ends with \, and native Windows argv parsing treats \\" as escaped quote.
REM Append '.' as a canonical-directory suffix so the quote is not preceded by \\.
if not exist "%~dp0falsifier.toml" (
  echo [A083][GPU_ENV] ERROR: falsifier.toml missing beside gpu_env_setup.cmd
  exit /b 21
)
call "%~dp0_sst_runtime\tools\setup_gpu_env.cmd" auto "%~dp0."
exit /b %ERRORLEVEL%
