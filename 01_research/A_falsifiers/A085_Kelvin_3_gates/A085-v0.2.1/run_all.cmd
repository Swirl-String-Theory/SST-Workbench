@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if defined SST_PYTHON (set "PY=%SST_PYTHON%") else (set "PY=python")
if "%~1"=="" goto :usage
"%PY%" tools\workbench_pipeline.py %*
exit /b %ERRORLEVEL%
:usage
echo Usage: run_all.cmd SELFTEST ^| SEEDS ^| PREFLIGHT ^| CONTROLS ^| GPU_PLAN
 echo        RUN_REFERENCE ^| RUN_ARC [--grid 256 --snapshots 3 --time 0.004 --dt 0.001]
 echo        GPU memory estimate is warning-only; Intel Arc DD32 applies to tracer positions.
 echo        ANALYZE --reference PATH --arc PATH --out FILE
 echo        CONTRACT --analysis FILE --out FILE
 echo        REPORT --contract FILE --out DIR
 echo        BOOTSTRAP --catalog-id Axxx --execute ...
exit /b 2
