# Euler 3D Free-Space Simulator v0.2.5 — GUI styling and numeric presets

See [README_GUI_v0.2.5.md](README_GUI_v0.2.5.md) for the new interface controls.

# Euler 3D Free-Space Simulator v0.2.5 — Guided Resolution Repair (v0.2.1 physics baseline)

**GUI additions and Windows quick start: see [README_GUI.md](README_GUI.md). Run `run_gui.cmd` or `run_gui.cmd DESKTOP`. The sections below describe the unchanged exploratory physics baseline and research limitations.**

**Status: DEVELOPMENT / UNRESOLVED.** This is a new, versioned research implementation, **not** a certified full-space Euler simulation and **not** a mass derivation. It builds on the existing `05_006_Euler3D_Patch_v0.1.0` while retaining that release unchanged.

## What is actually implemented

1. **Static, exact-in-the-continuum Gaussian-vortex construction** for *closed* curves in infinite space. Independently specified geometric torus amplitude `B0` and vortex Gaussian width `sigma`. One-dimensional midpoint quadrature of the Gaussian-smoothed free-space Biot–Savart energy, with correct finite self-cells (never skip `i=j`). Includes Gaussian and two-Gaussian-mixture profiles, matched second moments. A curve can have several components with self/mutual energy terms. Includes dimensionless length and `B*`.
2. **Free-space volumetric 3D Euler prototype.** A grid-truncated vorticity equation `omega_t = curl(u × omega)`, where `u=curl A` and `A(x)=int omega(y)/(4*pi*|x-y|) dy`, evaluated using 2N zero-padded Fourier **linear** convolution. The numerical grid kernel is smoothed on a scale `0.35*dx` that vanishes as resolution increases. CPU NumPy FP64; optional PyTorch backend for Intel Arc XPU/CUDA and CPU. RK4, non-periodic spatial differences, no viscosity or external forces.
3. **Initial solenoidality**: the continuous Gaussian line-current is exactly divergence-free, but discrete sampling is not. A discrete curl-of-curl reconstruction makes it divergence-free on the grid; the resulting relative difference in the initial field is measured, not hidden. It can be large at coarse resolution. This change is a major qualification condition.
4. **Free-space domain limitation**: the velocity operator has *no periodic images*, but the vorticity still lives on a truncated finite grid. If vorticity approaches the edge, the finite-domain Euler time evolution ceases to approximate an isolated free-space configuration. Boundary vorticity and energy drift are reported; no global error bound is claimed.
5. **Visualization**: after a dynamic run, `field_snapshots.npz` contains initial and final vector vorticity fields. When `matplotlib` is installed a `vorticity_final.png` point-cloud preview is saved. Vorticity threshold plots do not establish knot topology.
6. **Canon energy bookkeeping**: source citations and distinction between exact Euler field energy and research-track effective energy terms in `docs/CANON_SECTOR_EXCERPT.md`. The fourth accounting term `E_finite` is the remainder after removing a **declared** logarithmic self-energy; it is NOT a new physical source of energy.

## Requirements

Python 3.11+, `numpy`, `scipy`, `pytest` for tests, optionally `torch` with actual Intel XPU or CUDA support, and `matplotlib` for saved 3-D vorticity preview images. Ordinary Windows CMD is supported. Nothing from earlier releases is overwritten.

```bat
python -m pip install -r requirements.txt
run_all.cmd TEST
run_all.cmd PREFLIGHT
run_all.cmd STATIC
run_all.cmd RING_BENCHMARK
run_all.cmd COUPLING
run_all.cmd RING
run_all.cmd RUBAN
run_all.cmd DUAL
run_all.cmd GPU_XPU
run_all.cmd ARCHIVE
run_all.cmd CERTIFY
```

`CERTIFY` intentionally refuses certification until a **verified and actually executed** Euler Trajectory Generator v0.4.0 + Canonical Framework v1.1.2 adapter, convergence gates, and independent executed CPU/GPU results exist. This is intentional, not a defect.

Direct commands:

```bat
python -m free_euler static --samples 1024 --sigmas 0.012 0.02 0.04
python -m free_euler ring-benchmark --grid 48 --box 6 --sigma 0.3
python -m free_euler euler --geometry ring --grid 24 --box 6 --sigma 0.4 --t-end .006
python -m free_euler euler --geometry ruban --grid 32 --box 6 --sigma 0.4 --t-end .006
python -m free_euler euler --geometry ring --backend xpu --precision float32
```

`DUAL` records `BLOCKED_DUAL_EXECUTION` if Intel XPU is not available; it does not pretend that PyTorch CPU is a second hardware validation.\n\n`Euler Trajectory Generator v0.4.0` and `Canonical Framework v1.1.2` are **hard dependencies for certification**. Set:

```bat
set SST_EULER_GENERATOR=C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0
set SST_CANONICAL_FRAMEWORK=C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0
```

If Framework v1.1.2 is embedded in the generator, use the generator root for both variables (where `FRAMEWORK_CANONICAL_FREEZE.json` and `framework_preflight.py` exist).

The preflight calculates source-tree hashes and detects version-tag mismatches. **Where available, it also runs the official `verify_source.py` and `framework_preflight.py` on the actual installed provider files. It does not falsely claim runtime API parity.** A trusted provider API contract must be verified from installed files. Neither provider source is bundled because the files were not available for direct local execution. Exploratory static/ring runs are usable without them, but cannot be marked certified.

## What this does not do

- Does not prove nonlinear convergence to a smooth full-space Euler solution.
- Does not use periodic velocity-image interactions, but also does not provide an unbounded mesh or a certified finite-domain truncation bound.
- Does not equate a centerline tracer to an actual vortex line or assert topology conservation numerically.
- Does not obtain the true minimum-energy/rigidly translating Ruban state.
- Does not implement the physically unwarranted steric repulsion of the legacy simulator.
- Does not use Stokes drag or viscosities.
- Does not derive electron/proton masses, Compton frequencies, or independently measure effective bend/twist moduli.
- Does not mark a GPU test PASS if only CPU is available; PyTorch CPU parity is not a second spatial method.

## Research gates

| Gate | Status in this release | Scope |
|---|---|---|
| AS01 | LOCAL_NUMERICAL_EVIDENCE | Analytic T(p,q) curvature asymptotics and numerical integral |
| AS02 | UNRESOLVED | Thin-core logarithmic energy needs independent asymptotic convergence |
| AS03 | NOT_EXECUTED | Noncommuting collective core-overlap limit |
| AS04 | UNRESOLVED | Profile-invariant geometry response beyond logarithmic self-energy |
| AS05 | NOT_EXECUTED | LIA versus 3D Euler full convergence |
| AS06 | NOT_EXECUTED unless GPU actually run | GPU execution and numerical convergence |
| P0 | BLOCKED until provider API verified | ETG v0.4.0, Framework v1.1.2 |

Outputs: `./Euler3D_FreeSpace_Simulator_v0.2.3-outputs/<run_id>/`. `run_all.cmd ARCHIVE` creates `../Euler3D_FreeSpace_Simulator_v0.2.3-outputs.zip` and matching `.sha256`.

## Consistency of units and physical scale

Demo static energy uses `rho=1 kg/m^3`, `Gamma=1 m^2/s`, `R0=1 m`, seed coordinates interpreted in metres **for the chosen normalized example**, so energy output is J. Actual SST physical scaling requires a separate, physically justified map from seed length units to metres and the chosen physical density. Geometry B0 **is not** core radius. Relative renormalized energies depend on the reference scale `R0` and the core-profile definition; comparisons use a common R0 and sigma.


## GUI input repair (v0.2.3)

If the numerical core-to-cell criterion `sigma / (box/N) >= 1.5` fails, the desktop GUI opens a custom dialog containing only mathematically feasible correction buttons. Suggested changes are checked against **both** the core sampling and `margin >= 4*sigma` boundary guard and the existing `N <= 96` interactive cap. It can suggest an even-grid increase, a new sigma, reducing or expanding box, or paired changes. Enlarging box alone worsens sigma/h and is never offered as a false resolution fix. Each button applies the selected change and launches the Euler worker.

The optional **Auto-fix N only** checkbox (off by default) may increase even N without changing sigma or box, and only if its `N^3` memory-growth factor is at most 4. Otherwise manual approval is required. A selected correction is recorded in `config.json`, `provenance.json`, `result_ledger.json` and `RUN_REPORT.md` with original/effective inputs. A correction is a technical grid admissibility fix, **not** convergence certification.

The Vulkan viewer shows the same verified suggestions as in-panel buttons. No old steric barrier or legacy velocity correction is used.


## v0.2.5 -- robust archive report and GUI repairs

Run `run_all.cmd ARCHIVE` to create `Euler3D_FreeSpace_Simulator_v0.2.5-outputs/report.pdf` containing summaries, plots, run-by-run status, and explicit scientific conclusions for all currently discovered runs. The PDF is also contained in the versioned output ZIP. Default scan combines this version's output directory and sibling `Euler3D_FreeSpace_Simulator_v*-outputs` directories for reporting only; the ZIP does not repackage sibling raw NPZ arrays.

To include large existing run ZIP archives without uploading or extracting them:

```bat
python -m free_euler archive --run-source "D:\\data\\shorts20261107T070559025073Z_GUI_EULER.zip" --run-source "D:\\data\\other_run.zip"
```

The report reads JSON diagnostics and ledgers only. For independently computed pairwise full-field errors, append `--field-csv "C:\\data\\Euler3D_v0.2.3_N48-96_field_pairs.csv"`. The report labels this chart as imported evidence, not a newly computed field comparison. No PDF page may claim stability or certified convergence based only on low energy drift or a backend match.

All GUI grid ceilings (desktop Spinbox, Vulkan slider, RunConfig validation and repair suggestions) now permit even N through 256. **N=256 can consume far more than N=96**: peak FFT convolution memory, VRAM, RAM and snapshot disk writes must be checked on the target system. Automatic N repair retains the conservative 4x grid memory growth constraint. The default 100-step cutoff is raised to 10,000 so a 0.06/0.0005 run can complete 120 steps; an explicit stop or safety failure still records non-completion.

The P1C fixture tests clear the external Generator environment variables via `monkeypatch` so developer tests are hermetic on Windows; real provider runtime checks remain unchanged.

### Small uploadable results package

`ARCHIVE` also creates `../Euler3D_FreeSpace_Simulator_v0.2.5-REPORT_ONLY.zip` and its `.sha256`. This contains `report.pdf`, all-runs CSV/JSON, and per-run configuration/ledger/diagnostic metadata. **No volumetric NPZ arrays** are included. Use this compact ZIP to share diagnostic evidence when the original full-field archives are 500 MB to 1.8 GB; retain the originals locally for proper independent field-parity validation.
