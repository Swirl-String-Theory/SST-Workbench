@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "OUT=%~dp0..\SST_7Article_Closure_Holonomy_Blind_Falsifier_v0.2.0-outputs"
if not exist ".venv\Scripts\python.exe" (echo Missing .venv: run_all_smoke.cmd or create venv & exit /b 2)
set "PY=.venv\Scripts\python.exe"
set "GPU_PY=%SST7_GPU_PYTHON%"
if not defined SST7_GPU_PYTHON set "GPU_PY=%PY%"
"%PY%" -m sst7_physics.external execute --provider a075 --out "%OUT%\official_euler" --grid 48 --time .02 --dt .002 || exit /b 3
for %%S in (ruban_isolated ruban_plus_unknot ruban_plus_two_unknots ruban_plus_opposite_unknot leapfrog_pair leapfrog_pair_opposite leapfrog_far_null) do (
 "%PY%" -m sst7_physics.mixed_euler --mode %%S --backend cpu --grid 48 --time .02 --dt .002 --out "%OUT%\mixed_Euler\%%S\cpu" || exit /b 3
 "%GPU_PY%" -m sst7_physics.mixed_euler --mode %%S --backend xpu --grid 48 --time .02 --dt .002 --out "%OUT%\mixed_Euler\%%S\xpu" || exit /b 3
 "%PY%" -m sst7_physics.mixed_parity --cpu "%OUT%\mixed_Euler\%%S\cpu" --gpu "%OUT%\mixed_Euler\%%S\xpu" --out "%OUT%\mixed_Euler\%%S\PARITY.json" || exit /b 3
)
"%PY%" -m sst7_physics.mixed_compare --root "%OUT%\mixed_Euler" --out "%OUT%\mixed_Euler\COMPARISON.json" || exit /b 3
"%PY%" -m sst7_physics.fields --provider a075 --grid 32 --time .004 --dt .002 --out "%OUT%\volume_fields" || exit /b 3
"%PY%" -m sst7_physics.finalize --out "%OUT%" || exit /b 3
endlocal
exit /b 0
