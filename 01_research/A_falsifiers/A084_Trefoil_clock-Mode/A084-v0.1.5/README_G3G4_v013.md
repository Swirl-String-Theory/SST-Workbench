# A084-v0.1.3 — G3/G4 matrix-free and memory-bounded screening

**Status: DEVELOPMENT. All physical G3/G4 gates UNRESOLVED/BLOCKED.**

This is a new, additive version of A084-v0.1.2. It does not alter the pinned A080 Intel Arc native SYCL DD32 kernels, existing results, or original Ruban / Euler sources. Baseline code is retained for compatibility; new G3/G4 scripts are separate.

## Source method

- Physical problem: unforced periodic incompressible 3D Euler. A Ruban T(2,3) centerline (R0=1, B0=77/500) is smeared into Gaussian finite-width vorticity; it is **not** a verified material vortex tube. The background shear is added to the initial total field and then evolves jointly with the knot.
- G3: use an exact symmetry available on a periodic cube — translation — and measure both the instantaneous translation-relative Euler residual and the spatially optimized, grid-translation return distance. Compare the initial field to the current field by spectral cross-correlation, retaining **only one baseline Fourier field**; log scalar diagnostics as JSONL and discard past 3D states. Continuous box rotation is *not* an admissible symmetry; a free-space relative-rotation solution would require separately checked box independence.
- G4: implement a **matrix-free** Euler Jacobian action with pressure projection and 2/3 dealiasing. Validate its action via central finite differences, Galilean covariance and an exact advected transverse mode. The optional Arnoldi calculation samples instantaneous Ritz values of a **frozen** base, not a periodic-orbit Floquet map. It therefore returns diagnostic-only even if numerical eigenpair residuals are small.
- G3 passing cannot be inferred from a low return distance: one must independently prove a coherent material tube and sufficiently long relative-equilibrium or periodic orbit, accounting for symmetry and finite-box effects.
- G4 physical PASS is structurally **not emitted** by any v0.1.3 path. A subsequent version must implement a time-dependent, verified-orbit matrix-free Floquet propagator and mode localization / stability / multi-probe tests.

## Memory strategy (actually implemented)

1. `LeanEulerCPU` replaces three persistent full `N^3` wave-number arrays with 1D broadcast arrays, while retaining the independent old solver as a parity oracle.
2. `rk4_base_step` advances only **one** nonlinear Euler field for G3 (instead of a two-field tangent/pair simulation), avoiding duplicate RK stages.
3. `ReturnMonitor` retains one initial Fourier vector and measures translated return from Fourier cross-correlation without storing 3D snapshots over time; only compact JSONL samples are emitted.
4. `scipy.sparse.linalg.LinearOperator` supplies matrix-free Jacobian-vector products to Arnoldi; no dense Jacobian is allocated. ARPACK vector counts are explicitly capped.
5. A conservative preflight estimates CPU memory and the unchanged A080 native DD32 memory. Under the legacy 10 GiB Intel A770 budget, the native `N=256` lane is **BLOCKED**, and no FP32 fallback is permitted for DD32 qualification.

This saves memory on the **CPU G3/G4 path only**. It does **not** claim a memory-optimized GPU G4/Floquet implementation; native Intel DD32 still only executes paired nonlinear Euler on the supported powers-of-two grids.

## Run order on Windows

```bat
run_all.cmd                  REM Original+new unit tests, no heavy runs
run_g3g4_plan.cmd           REM Preflight and memory ladder, no science
run_g3g4_cpu_smoke.cmd      REM New N16 CPU Euler G3 diagnostic, no G4 eigenmode
run_g4_ritz_diagnostic.cmd  REM Optional CPU frozen-base Ritz sample, never G4 PASS
```

The new scripts create output directories once and refuse overwrite. For `N=64/128`, copy `configs/g3g4_cpu_smoke_n16.json` under a new file name, set `N`, `steps`, `dt`, and the RAM budget consciously, then invoke `python scripts/g3g4_screen.py --config ... --output ...`. Do not call these resolved physical runs.

## Canonical integration / unresolved source provenance

The package inherits Canonical Framework v1.1.2 and Euler Trajectory Generator v0.4.0 source-manifest declarations. A declaration is **not** proof of actual framework execution. Existing v0.1.2 native source preflight commands are preserved. Require verified external roots (e.g. `SST_EULER_GENERATOR_ROOT`, `SST_A075_SOURCE_ROOT`) before official certification. `app_07-v0.2.0` is a **render-only** consumer of report-contract data; report generation must never change scientific gate statuses.

## Required next release: G4 physical completion

- Verify material core/topology and relative equilibrium or long periodic orbit, excluding trivial short-time returns (G3).
- Implement replay/checkpointed tangent flow and a matrix-free Floquet monodromy over a certified orbit, not frozen-base Ritz values (G4).
- Establish eigenpair residuals, localization, independent probes, many cycles and stability under perturbation amplitude; separate spatial, temporal, core-profile and periodic-box ladders (G4/G8).
- Independently compare full fields CPU FP64 / actual GPU DD32. If native GPU memory blocks resolved grids, introduce separately implemented, tested out-of-core / domain-decomposed DD32 kernel; do **not** label the v0.1.2 worker memory-saving (G7).
- Only then identify the **same-mode** M/K/G matrices (G6), and only later clock universality (G9).

## Epistemic firewall

No alpha, electron mass, Compton frequency, Swirl Clock factor or GR redshift target is fitted or used in simulation. Diagnostic matrices from v0.1.2 use toy displacement fields; they are not a mode-matched M/K/G identification. Software regressions and valid Fourier-space symmetry checks do **not** constitute a successful physical falsifier.
