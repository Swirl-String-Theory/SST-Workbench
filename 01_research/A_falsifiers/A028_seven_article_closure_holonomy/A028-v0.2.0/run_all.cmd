@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "OUT=%~dp0..\SST_7Article_Closure_Holonomy_Blind_Falsifier_v0.2.0-outputs"
if not exist ".venv\Scripts\python.exe" (
 echo [SST7] Creating isolated Python environment...
 py -3 -m venv .venv || exit /b 2
)
set "PY=.venv\Scripts\python.exe"
echo [SST7 1/6] Installing minimal CPU scientific requirements...
"%PY%" -m pip install -r requirements_physics.txt || exit /b 2
echo [SST7 2/6] Independent Python reference and blind infrastructure tests...
"%PY%" -m sst7_physics.test_all || exit /b 2
echo [SST7 3/6] Frozen blind Ruban + leapfrogging model pilot...
"%PY%" -m sst7_physics.campaign full --profile pilot --out "%OUT%" || exit /b 2
echo [SST7 4/6] Pinned official Euler 0.4.0 and Framework 1.1.2: NumPy CPU / Intel XPU GPU...
"%PY%" -m sst7_physics.external execute --out "%OUT%\official_euler" --grid 48 --time .02 --dt .002
if errorlevel 1 (
 echo [SST7] EULER VALIDATION BLOCKED OR FAILED. Blind model outputs preserved.
 echo [SST7] For Arc: set SST7_GPU_PYTHON to the XPU-enabled environment Python.
 exit /b 3
)
set "GPU_PY=%SST7_GPU_PYTHON%"
if not defined SST7_GPU_PYTHON set "GPU_PY=%PY%"
echo [SST7 5/6] Ruban + two unknots AND two-ring leapfrogging on independent real 3D Euler paths...
for %%S in (ruban_isolated ruban_plus_unknot ruban_plus_two_unknots ruban_plus_opposite_unknot leapfrog_pair leapfrog_pair_opposite leapfrog_far_null) do (
 "%PY%" -m sst7_physics.mixed_euler --mode %%S --backend cpu --grid 48 --time .02 --dt .002 --out "%OUT%\mixed_Euler\%%S\cpu" || exit /b 3
 "%GPU_PY%" -m sst7_physics.mixed_euler --mode %%S --backend xpu --grid 48 --time .02 --dt .002 --out "%OUT%\mixed_Euler\%%S\xpu" || exit /b 3
 "%PY%" -m sst7_physics.mixed_parity --cpu "%OUT%\mixed_Euler\%%S\cpu" --gpu "%OUT%\mixed_Euler\%%S\xpu" --out "%OUT%\mixed_Euler\%%S\PARITY.json" || exit /b 3
)
echo [SST7 6/6] Pinned CPU Euler volume and pressure diagnostic...
"%PY%" -m sst7_physics.mixed_compare --root "%OUT%\mixed_Euler" --out "%OUT%\mixed_Euler\COMPARISON.json" || exit /b 3
"%PY%" -m sst7_physics.fields --provider a075 --grid 32 --time .004 --dt .002 --out "%OUT%\volume_fields" || exit /b 3
"%PY%" -m sst7_physics.finalize --out "%OUT%" || exit /b 3
echo [SST7] Completed model screen + independent CPU and XPU Euler screening. Scientific status remains UNRESOLVED.
endlocal
exit /b 0
