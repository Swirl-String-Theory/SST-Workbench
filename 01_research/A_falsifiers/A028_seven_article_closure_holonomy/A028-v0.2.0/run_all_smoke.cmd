@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (py -3 -m venv .venv || exit /b 2)
".venv\Scripts\python.exe" -m pip install -r requirements_physics.txt || exit /b 2
".venv\Scripts\python.exe" -m sst7_physics.test_all || exit /b 2
".venv\Scripts\python.exe" -m sst7_physics.campaign full --profile smoke --out "%~dp0..\SST_7Article_Closure_Holonomy_Blind_Falsifier_v0.2.0-smoke-outputs" || exit /b 2
".venv\Scripts\python.exe" -m sst7_physics.external preflight --out "%~dp0..\SST_7Article_Closure_Holonomy_Blind_Falsifier_v0.2.0-smoke-outputs\official_euler"
echo [SST7] SMOKE complete. GPU NOT_EXECUTED; scientific certification NOT_GRANTED.
endlocal
