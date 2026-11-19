# v0.2.1 — P1C provider integration repair only

The original v0.2.0 physics implementation remains unchanged. New `free_euler/provider_bridge.py` consumes **actual** Generator v0.4.0 CPU and Intel-XPU A075 ZIP runs. All declared member hashes and the available companion archive SHA256 checks are verified. Sources/seed, timestep, grid, solver units and initial tracers must match. It reports actual matched trajectory errors. It never claims full velocity/vorticity field parity from passive trajectories.

Run from this folder (Windows cmd.exe):

```bat
set "ETG=C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0"
set "SST_EULER_GENERATOR=%ETG%"
set "SST_CANONICAL_FRAMEWORK=%ETG%"
set "A075_ROOT=C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.9"
python -m pytest -q tests
python -m free_euler provider-preflight --source-root "%A075_ROOT%"
python -m free_euler provider-import --cpu-archive "C:\path\to\a075_cpu.zip" --gpu-archive "C:\path\to\a075_gpu.zip" --source-root "%A075_ROOT%" --require-live
python -m free_euler archive
```

Alternative runner: `run_all.cmd PROVIDER_IMPORT "C:\path\to\cpu.zip" "C:\path\to\gpu.zip"`. It requires the official Generator tree and installed A075 root. **No fallback to a fabricated provider**.

`provider-import` output: `provider_ingest.json`, separate original run manifest/diagnostic JSON, `result_ledger.json` in a timestamped `Euler3D_FreeSpace_Simulator_v0.2.1-outputs/` run. `--require-live` refuses P1C completion when the frozen provider cannot be instantiated.

On systems without the Windows source trees, omitting `--require-live` permits verified **offline archival ingestion only** and marks P1C live API `NOT_EXECUTED`. This is useful to audit the supplied run ZIPs, not to close the live integration gate.

The legacy `preflight` stays fail-closed for general Euler certification. `P1C` is a separate technical gate; it is not an assertion of free-space Euler convergence. See `docs/P1C_MATCHED_GRID_PLAN.md`.
