> **v0.2.1 GPU policy:** Intel Arc `N=256` is now supported without `--allow-large`. The **estimated GPU VRAM threshold is advisory only** (not a hard preflight); genuine hardware/device and OOM errors remain authoritative. DDR32 here means **compensated tracer coordinates only**; Euler FFT and PDE evolution use FP32/complex64. See `docs/A085-v0.2.1_GPU_VRAM_POLICY.md`.

**Optional estimate preview:** `run_all.cmd GPU_PLAN --grid 256 --installed-vram-gib 16 --vram-limit-gib 12` (always advisory).

**One-click CMD:** `run_arc_N256_dd32_tracer.cmd` (does not call or modify central environment; requires configured source paths).

**Quick run:** `run_all.cmd RUN_ARC --grid 256 --time 0.004 --dt 0.001 --box 10 --core 0.42 --cutoff-k 4 --snapshots 3`

# A085 Kelvin Three-Gates Falsifier v0.2.1 - Canonical Framework / Ruban / Euler / app_07

**Status: SOURCE-INTEGRATED DEVELOPMENT. Three scientific Kelvin gates NOT CERTIFIED.**

This version is a CREATE-ONLY follow-up to v0.1.0 and retains its analytic software controls. It does not mutate frozen Framework/Euler/A075/PDF Visualizer source trees.

## Exact integrations (verified against Google Drive source documentation)

| Dependency | Selected source | What is actually provided |
|---|---|---|
| Framework | **v1.1.2 CANONICAL_FROZEN** attestation from ETRG v0.4.0 | 163-file source verification through original `framework_bootstrap.resolve_framework_root()`. The source freeze only establishes source identity and technical A999 qualification. |
| Euler generator | `EulerTrajectoryResolutionGenerator_v0.4.0` | Existing, unchanged A075 CPU FP64 and Intel XPU FP32/complex64 Euler kernels, called directly via `resolver.adapters.Adapter`, `resolver.run.rk4_shared` and `resolver.gpu_core.TorchField` to save raw 3D velocity fields. |
| GPU DD32 | Existing Intel Arc position compensation in ETRG v0.4.0 | **DD32 ONLY in tracer-position accumulation, NOT in Euler RHS/FFT.** The requested full-Euler DD32 GPU scientific gate is **BLOCKED** pending new kernel & validation. No fake DD32 claim. |
| Ruban T(2,3) | Three exact-origin analytic seed variants (2048/4096 equal arc, 2048 uniform theta) | Original XYZ source bytes + manifest + SHA256 verification. `B0=77/500=0.154` is *torus minor radius*, **not** Euler Gaussian core or filament core size. |
| PDF Visualizer | `app_07-v0.2.0` | Real `report_contract_v1.schema.json` and `python -m app07 validate/render` offline API. The renderer never certifies physics. |

The three original source-generated seeds have original SHA-256s:

- `N2048_EQUAL_ARCLENGTH`: `127de915c8eaae59325b8bd2697a0ab50c71eb1c5cf0a91fc55ed44de70fcc89`.
- `N4096_EQUAL_ARCLENGTH`: `edc5c9d06c1014c2bfbeab5efec765d467c3b1744c37bfb9d4599793a61207e9`.
- `N2048_UNIFORM_THETA`: `f09ff739435bb748363182c4ecbffe3f66d70b71fe05940141893097a084d62c`.

The seed was reconstructed analytically from Ruban's paper; the exact unpublished initial perturbations and author's actual vertex discretization are not in this package.

## Windows prerequisites

Set these through your central SST environment, or edit `config_env_example.cmd` and `call` it locally:

```bat
set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
set "SST_EULER_GENERATOR=C:\PATH\TO\EulerTrajectoryResolutionGenerator_v0.4.0"
set "SST_A075_ROOT=%SST_WORKBENCH_ROOT%\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.9"
set "SST_PDF_VISUALIZER=%SST_WORKBENCH_ROOT%\05_apps\app_07_PDF_Diagnozer_Analyser_Visualizer\app_07-v0.2.0"
set "SST_PYTHON=%SST_WORKBENCH_ROOT%\.venv\Scripts\python.exe"
```

**Do not automatically install CPU-only Torch over your Intel XPU build.** Use the existing tested environment. Project dependencies for the analysis are NumPy, pytest, jsonschema, reportlab; GPU execution additionally requires Intel-enabled Torch and the original pinned solver's dependencies.

## Commands

From the extracted `Kelvin_Three_Gates_v0.2.0` folder:

```bat
run_all.cmd SELFTEST
run_all.cmd SEEDS
run_all.cmd CONTROLS
run_all.cmd PREFLIGHT
```

`PREFLIGHT` checks source identity, the exact v1.1.2 163-file Canonical runtime, A075 source and its Ruban seed, and app_07 schema. It stops with status `BLOCKED` if any source is missing or modified.

Execute **two separate genuine Euler-field snapshot runs** on the Windows machine:

```bat
run_all.cmd RUN_REFERENCE --grid 32 --time 0.004 --dt 0.001 --box 10 --core 0.42 --cutoff-k 4
run_all.cmd RUN_ARC       --grid 32 --time 0.004 --dt 0.001 --box 10 --core 0.42 --cutoff-k 4
```

Both create immutable timestamped `outputs/KELVIN_EULER_<backend>_<N>_<timestamp>/` with `SNAPSHOTS.npz` + `RUN_METADATA.json`. These N=32 settings are **an under-resolved smoke screen, NEVER a physical pass**: Ruban `0.154` occupies 0.493 cells at `L=10,N=32`. For >=4 cells on this physical radius, `N>=260`, and even that does not prove core resolution, box convergence, or full DD32.

When two actual output folders exist, replace the placeholders below:

```bat
run_all.cmd ANALYZE --reference "C:\...\KELVIN_EULER_reference_32_..." --arc "C:\...\KELVIN_EULER_arc_32_..." --out "C:\...\matched_analysis.json"
run_all.cmd CONTRACT --analysis "C:\...\matched_analysis.json" --out "C:\...\report_contract.json"
run_all.cmd REPORT --contract "C:\...\report_contract.json" --out "C:\...\Kelvin_app07_REPORT" --engine pdflatex
```

app_07 produces `report.pdf`, `contract.pdf`, TeX, plots based on measured data only, report ZIP and hashes. It **requires** app_07 v0.2.0 and a LaTeX installation for PDFs; `--engine none` creates LaTeX without pretending a PDF was generated.

### Official Framework instance: CREATE-ONLY

For **A085-v0.2.1**, the original family **A085 must already exist in both canonical registries**, and the new version destination must not exist. A new catalog family must not be silently created:

```bat
run_all.cmd BOOTSTRAP --catalog-id A085 ^
  --hierarchy-json "C:\...\family_hierarchy.json" ^
  --catalog-json "C:\...\catalog_index.json"
```

`A085` is the requested existing family ID. The create-only bootstrap rejects A085 when absent from either live registry; it does not register the family automatically. The dry-run (without `--execute`) prints the exact command. `--execute` calls the **original v1.1.2** `tools/new_falsifier.py`, copies the Canonical runtime and creates `A085-v0.2.1`, preserving template sources while adding Kelvin contracts/adapters. This is **not** an official Framework instance FREEZE: its experiment/pipeline.py, backend_matrix.py and report still require full scientific implementation and independent GPU validation. The original runtime must remain hash-clean.

## Scientific gates and statuses

| Gate | Measured from captured data | Explicit disqualifier |
|---|---|---|
| K01 internal cascade | Physical-cutoff Fourier `eta_UV(t)` from genuine 3D Euler fields | Existing isolated Ruban has zero binary encounters and no localized intrinsic spectral mode decomposition. `BLOCKED`. |
| K02 finite-core matching | Actual velocity cross-sections around hashed Ruban XYZ, independent `a_core=core` | Smooth core, overlapping branches, no material tube, no robust matching/stability convergence. `UNRESOLVED`. |
| K03 orientation universality | Optional independently measured `distance,orientation_id,force_radial` CSV | Original Euler generator does not output forces, and energy-gradient proxies are not force measurements. `BLOCKED`. |
| P-DD32-EULER | Requested full precision on GPU | Original ETRG GPU Euler kernel remains FP32. `BLOCKED`. |

**2 output files ≠ two independent scientifically qualified backends.** Matching seeds and time are necessary but not sufficient; validation requires independently executed true Euler kernels, convergence, conservation, topology and blind preregistration. Snapshot interpolation does not track a material vortex tube.

## Package structure

- `kelvin3g/` — inherited mathematical diagnostics + new source verification, real Euler field captures, matched analysis, app_07 report adapter.
- `seeds/` — 3 genuine Ruban XYZ variants + original manifest.
- `reference_attestations/` — source freeze, ETRG source hash manifest, app_07 schema snapshot; none is a live device attestation.
- `tools/` — extract core profiles (A075-centered cell-grid fix), import snapshots, bootstrap canonical instance, pipeline CLI.
- `framework_integration/` — future official instance science supplement and unqualified adapter.
- `tests/` — analytic, negative, source-integrity and schema regressions.
- `docs/` — previous tests/contracts and new precision/certification notes.

Output names contain unique IDs and are never silently overwritten. Run archives contain immutable results, PDF contract where generated, ZIP+SHA-256. Private reveal materials remain outside public packages.

## Scientific references

See `docs/REFERENCES.tex`. Original non-original ideas: Kelvin (1884), Helmholtz (1858), Saffman (1992), Ruban (2018).

## v0.2.1 changelog
- New separate A085-v0.2.1 source release; v0.2.0 unmodified.
- Warning-only estimated GPU VRAM threshold; actual XPU OOM still fails.
- N=256 accepted without `--allow-large`; N>256 still asks approval.
- SHA-256 tracer high/low DD32 output.
- Additional tests for N=256 and warning-only policy.

**Compatibility fixture:** `examples/A085-v0.2.1_COMPAT_ANALYSIS_FROM_v0.2.0.json` analyzes the user-supplied earlier N32 outputs. This is **not** a new N256 experiment or v0.2.1 hardware evidence. It includes paths from the build environment solely to trace the analysis.
