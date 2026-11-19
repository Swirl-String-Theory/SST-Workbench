@echo off
setlocal
set "SST_BOOTSTRAP_ROOT=%~dp0"
where python >nul 2>nul
if not errorlevel 1 (
    python -B "%SST_BOOTSTRAP_ROOT%tools\sst_env.py" %*
) else (
    where py >nul 2>nul
    if errorlevel 1 (
        echo ERROR: Python 3.11+ niet gevonden via python of py -3. 1>&2
        exit /b 9009
    )
    py -3 -B "%SST_BOOTSTRAP_ROOT%tools\sst_env.py" %*
)
exit /b %errorlevel%
