@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (py -3 -m venv .venv || exit /b 2)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements_physics.txt || exit /b 2
"%PY%" -m sst7_physics.test_all || exit /b 2
set "OUT=%~dp0..\SST_7Article_Closure_Holonomy_Blind_Falsifier_v0.2.0-extended-outputs"
"%PY%" -m sst7_physics.campaign full --profile extended --out "%OUT%" || exit /b 2
"%PY%" -m sst7_physics.qualify --execute --out "%OUT%\qualification" || exit /b 3
"%PY%" -m sst7_physics.finalize --out "%OUT%" || exit /b 3
endlocal
exit /b 0
