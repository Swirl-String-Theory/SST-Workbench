@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else (set "PY=python")
if "%~1"=="" goto :usage
"%PY%" tools\workbench_pipeline.py %*
exit /b %ERRORLEVEL%
:usage
echo Usage: run_all.cmd SELFTEST ^| SEEDS ^| PREFLIGHT ^| CONTROLS
 echo        RUN_REFERENCE ^| RUN_ARC [options]
 echo        ANALYZE --reference PATH --arc PATH --out FILE
 echo        CONTRACT --analysis FILE --out FILE
 echo        REPORT --contract FILE --out DIR
 echo        BOOTSTRAP --catalog-id Axxx --execute ...
exit /b 2
