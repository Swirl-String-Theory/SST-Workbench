@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (py -3 -m venv .venv || exit /b 2)
".venv\Scripts\python.exe" -m pip install -r requirements_physics.txt || exit /b 2
".venv\Scripts\python.exe" -m sst7_physics.test_all || exit /b 2
echo [SST7] PHYSCONTROLS PASS. No physical Euler qualification implied.
endlocal
exit /b 0
