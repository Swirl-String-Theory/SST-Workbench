# A077_EM_Leapfrogging_v0.1.1 — Framework/Euler bridge (development)

**Status: DEVELOPMENT / NOT CERTIFIED.** This release adds a safe external-process bridge to the **actual** Euler Trajectory Resolution Generator v0.4.0 and the generator's **Canonical Framework v1.1.2** preflight; its parent directory remains unchanged. The provided two-helix Rosenhead–Moore filament benchmark is **not** a full finite-core Euler solution. The externally pinned A077 Euler provider is a **different, older ring initial condition**, useful as a separately labeled CONTROL, not a same-seed helix comparison. No new EM physics or Ruban result is claimed.

## Install and run (Windows)

Install this folder *beside* the existing v0.1.0:

```
C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A077_Electron_Layer_Leapfrogging\
  A077_EM_Leapfrogging_v0.1.0\
  A077_EM_Leapfrogging_v0.1.1\
  A077_EM_Leapfrogging_v0.1.1_outputs\      [created automatically]
```

Activate the existing Python/Euler/oneAPI shell before running. Do **not** replace the installed XPU-enabled Torch with a CPU-only wheel.

Basic command (10 unit tests, helical filament benchmark, optional PNG, external technical discovery):

```cmd
run.cmd
```

When the v0.4.0 generator is discoverable inside `SST_WORKBENCH_ROOT`, the runner invokes `framework_preflight.py`, verifies the `v0.4.0` generator version, confirms the canonical framework report's `1.1.2` and 163 verified source files, and checks the legacy A077 pinned `science/euler_field.py` plus `configs/euler_pilot.json` via `resolver.adapters.check_source()`. The latter remains separate from **official** Framework `FREEZE/CERTIFY` (neither is invoked).

If auto-discovery does not find the generator, specify **its actual on-disk location**, not a guessed path:

```cmd
set "SST_EULER_GENERATOR_ROOT=C:\path\to\EulerTrajectoryResolutionGenerator_v0.4.0"
set "SST_EULER_A077_SOURCE=C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A077_Electron_Layer_Leapfrogging\A077-v0.1.0"
run.cmd --strict-external
```

The `SST_EULER_A077_SOURCE` directory must contain the *unchanged*, source-hash-pinned files. If your actual pinned source is elsewhere, point to it. No fallback to an arbitrary similarly named solver is allowed.

**Opt-in external Euler control:**

```cmd
run.cmd --euler cpu --strict-external --grid 48 --time 0.02 --dt 0.002
run.cmd --euler xpu --strict-external --grid 48 --time 0.02 --dt 0.002
```

`--euler xpu` calls `resolver.gpu_run --device xpu --precision dd32-tracer --execute`, so it can be compute intensive. Euler FFT remains **FP32/complex64**; DD32 applies to tracer position accumulation only, and cannot be called full Euler DD32. To run both independent control lanes: `run.cmd --euler both --strict-external`. Commands are source-locked; they fail closed if unavailable. The external generator's own outputs and manifest are kept unmodified under `external_euler/cpu` or `external_euler/xpu` inside the A077 run folder.

## Output contract

`run.cmd` writes **nothing into the version's source directory**, apart from no new files at all. Default output root is its sibling folder:

```
A077_EM_Leapfrogging_v0.1.1_outputs\
  A077_EM_Leapfrogging_v0.1.1_<UTC_RUN_ID>\
    filament\
      results.json
      symmetric_trace.csv
      symmetric_end.npy
      shifted_trace.csv
      shifted_end.npy
      helices_trace.png   [if matplotlib available]
    logs\
    external_euler\       [only on explicit --euler execution]
    TECHNICAL_PREFLIGHT.json
    GATE_LEDGER.json
    RUN_MANIFEST.json
    HEARTBEAT.json
    OUTPUT_MANIFEST.json
  A077_EM_Leapfrogging_v0.1.1_<UTC_RUN_ID>_outputs.zip
  A077_EM_Leapfrogging_v0.1.1_<UTC_RUN_ID>_outputs.zip.sha256
```

Set `A077_OUTPUT_BASE` or pass `--out-base` to change that sibling destination. Any attempt to write into the version source folder is rejected. The zip's CRC is verified. `OUTPUT_MANIFEST.json` contains SHA-256 for every run file other than itself. Logs are preserved even when a subcommand fails; an incomplete external run is never labeled PASS.

## Exact integration boundaries

| Component | Integration made in v0.1.1 | Scientific status |
|---|---|---|
| Python 2-helix filament surrogate | Unit tests + short RK4 simulation, output redirected | `EXPLORATORY`, not 3D Euler |
| Euler Generator v0.4.0 | Real external `resolver.run` and `resolver.gpu_run` CLI invocation, pinned input check | **A077 legacy ring control only** |
| Framework v1.1.2 | Real `framework_preflight.py` subprocess with JSON check | Technical verification only; not `FREEZE/CERTIFY` |
| Intel Arc GPU | Optional XPU execution and `GPU_BACKEND_EVIDENCE.json` readback | `GPU_FP32_SCREENING_ONLY` when truly executed |
| General EM mapping | Algebraic negative control retained | Local map **FAIL**; general EM unresolved |
| Two-helix fully coupled Euler | **Not** implemented in frozen external generator | `NOT_RUN` |
| Ruban Trefoil seed | Not connected here | `NOT_RUN` |

The generator's A077 source pin is *not* this new EM-falsifier source. No changes to generator/framework source files are performed.

## Why a same-signed two-helix Euler seed cannot simply be dropped into the periodic solver

For a velocity field periodic on a three-torus, `integral_volume curl(v) dV = 0`. Two co-oriented helices winding axially through the periodic cell carry a nonzero mean axial vorticity flux, which cannot be produced by the curl of a strictly periodic velocity field without compensating background flux, different boundary conditions, or an oppositely signed structure. The physically correct domain/compensation is a new scientific modeling choice, not an invisible preprocessing operation. Hence this bridge intentionally refuses to mislabel the older, finite-ring Euler output as *two-helix Euler validation*.

A proper v0.2.0 helical Euler test must pre-register a compatible domain/compensation, inject the finite-core helix vorticity into the Euler field solver, track material vorticity (not passive tracers alone), and run grid, time, core-profile, box-length and energy/helicity conservation ladders for both independent lanes before making stability or EM claims.

## Previous results and citations

`PREVIOUS_V010_OUTPUTS.zip` preserves the **user-provided** prior output set for hashable provenance. It is **read-only evidence**; no prior v0.1.0 result is claimed to have been rerun by v0.1.1.

```latex
\bibitem{VelascoFuentes2020}
O. Velasco Fuentes and A. C. Espinosa Ramirez (2020),
``Leapfrogging Helical Vortices,''
APS Gallery of Fluid Motion.
https://doi.org/10.1103/APS.DFD.2020.GFM.V0046

\bibitem{Hietala2016}
N. Hietala, R. H\"anninen, H. Salman, and C. F. Barenghi (2016),
``Leapfrogging Kelvin waves,''
Physical Review Fluids 1, 084501.
https://doi.org/10.1103/PhysRevFluids.1.084501
```
