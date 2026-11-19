**New v0.3.14:** exact evolved Intel native SYCL Euler velocity snapshots and optional WG14 host vorticity field-line diagnostics; see `README_v0314_EVOLVED_VORTICITY_SNAPSHOTS.md`. No GPU science execution is claimed by this source release.

**New v0.3.13 — WG13 actual projected-vorticity field-line winding.**
[Full protocol, CLI commands, and qualification limits](README_v0313_PROJECTED_VORTICITY_WINDING.md).
`run_vorticity_winding_gate.cmd` publishes `REPORT.pdf` and immutable ZIP;
`--with-winding-gate` optionally appends the host diagnostic to native Intel Euler research runs.
**Measured t=0 normal-frame rotation is NOT certified integer winding.**

**New v0.3.12:** explicit signed geometric chirality / projected-field mirror parity gate, with opt-in `--chirality mirror`; see `README_v0312_CHIRALITY_SIGN.md`. **Original is unchanged by default.**

**Historical native SYCL v0.3.11:** launcher `perturbation_mode` is now explicitly defaulted to `k1`; use `--check-input-only` before running. See `README_v0311_NATIVE_INPUT_FIX.md`.

# A080-v0.3.14 — Native SYCL-DD32 optimization research (optional)

**New optional C++/Intel oneAPI-SYCL full Euler path:** [build/run and scientific qualification](README_NATIVE_SYCL_DD32_v039.md).

The existing PyTorch Intel DD32, NVIDIA CUDA FP64, native C++ FP64 and
Framework 1.1.2 routes remain available and unchanged.

# A080-v0.3.14 — Actual observation growth fitting + automatic GPU reports

This is a NEW separate instance; v0.3.6 and its frozen protocol are not modified.
Framework v1.1.2 runtime is bundled byte-exact. Euler Generator v0.4.0 original
`rk4_shared` is used for a one-step API reference only, not for production
seeding of A080.

The current primary growth fit is `A080-GROWTH-FIT-3`. It uses six integrated
Euler states, **never interpolation**. The historical twelve-point fit remains
under `fit.interpolated_v036_diagnostic` only. A time-step refinement can be
compared only when the six actual observation times, geometry, perturbation,
physical final time, and measurement contract agree.

- [Current observation-clock protocol and exact run commands](README_v037_OBSERVATION_CLOCK.md)
- [Historical v0.3.6 implementation notes](docs/README_V036_HISTORICAL.md)
- [Validation status and unresolved scientific gates](VALIDATION.md)

## Installation (Windows CMD)

Extract `A080-v0.3.13/` alongside v0.3.12 under:

`C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\`

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\A080-v0.3.14
python verify_selfcontained.py
python -m pytest -q tests_a080
run_all.cmd EULER_CHECK
run_all.cmd EULER_API_CHECK
run_all.cmd FREEZE
run_all.cmd BACKEND_PREFLIGHT
```

`BACKEND_PREFLIGHT` tests device/build readiness but not scientific GPU parity.
For short real GPU numerical runs use `run_gpu_cuda_fp64.cmd` and
`run_gpu_dd32.cmd` as documented above. The two accelerator research lanes
remain separate from the Framework native-worker identity attestation.

## Pairwise convergence audit (without re-running Euler)

```bat
python compare_growth_runs_v037.py --run-a "older_run.zip" --run-b "refined_run.zip" --mode temporal
```

The audit creates a new create-only `A080_Twisted_Torus_Euler_Growth_v0.3.8-...-outputs/`
folder and a SHA-256-verifiable ZIP in the parent directory; does not
alter old files. It **refuses** mismatched box, core, epsilon, N, samples,
physical end time, provider, or missing real observation times. Use
`--mode backend` only to compare distinct compute providers at the same dt.

## Important physical limitations

A negative finite-time \(\Delta\sigma\) does not establish a stable knot.
Qualified integer winding after solenoidal projection, topology, a nonoverlapping resolved core,
spatial/time/core convergence, and blinded independent validation remain
unresolved. The primary acceptance threshold was not met by historical runs.

**Scientific status: UNRESOLVED.** No new Intel or NVIDIA execution on the
release build host; run hardware validation locally before citing it.

## New in v0.3.8: GPU diagnostic PDF report

Each `run_gpu_cuda_fp64.cmd` / `run_gpu_dd32.cmd` scientific run generates:

- `<run>-outputs/REPORT.pdf` (also inside the checksum-verified ZIP);
- `<run>_DIAGNOSTIC_FALSIFIER_REPORT.pdf` beside the version folder;
- `report/FALSIFIER_REPORT.tex`, `report/AUTO_RESULTS.tex`, and `REPORT_PUBLICATION.json`.

Uses the **embedded Framework v1.1.2 report compiler** and unchanged protocol,
with explicit standalone-lane qualification. If LaTeX is not installed,
ReportLab creates a **degraded diagnostic** PDF, never a qualified report.
The Framework `run_all.cmd FULL` reporting route is unchanged and independent.
To generate a post-hoc report for an old v0.3.7 diagnostic ZIP, without
running a GPU or rewriting its archive:

```bat
python report_existing_precision_zip.py --archive "C:\full\path\old_v037-outputs_DIAGNOSTIC.zip"
```

Technical 2-3-step runs are possible only as smoke tests; the primary fit
requires all six actual observation times. The `--dt-max` parameter is an
upper bound because CFL and observation-clock boundaries also constrain steps.
