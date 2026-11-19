# A076-v0.3.0 — Ruban Dynamics and High-N A/B Reaudit

**Status: DEVELOPMENT / NOT YET EXECUTED ON USER WINDOWS GPU.**

This is a **create-only** scientific overlay for an existing local Falsifier Framework **v1.1.0 RC2**. It never edits A076-v0.1.0 or A076-v0.2.0. The v0.2.0 FULL BLIND ZIP is bundled byte-exact as read-only prior evidence (SHA-256 `b9733a...2292ba`), not recomputed or relabeled.

## Why v0.3.0 exists

The previous FULL report stated `A_SUPPORTED_WITHIN_GRID_SCOPE`. The original detector helper `events_of()` incorrectly required keys absent from the v0.1.2.4 canonical event records. The actual FULL data contain quality-passing m=2 growth events at N160 and N192. **A is retracted to UNRESOLVED**, not promoted to B. N96/N128/N160/N192 have non-unique and changing branch brackets. Hence **B stays UNRESOLVED**, and **C remains NOT_EVALUATED**.

v0.3.0 also includes the **actual A007 Ruban analytical reconstruction**, 1024 XYZ vertices, SHA-256 `e326ac25afb23a30ef0e70a2bb9f530958c8efd8dab1feca8e5aa30a5ae0c632`. It is derived from the 77/500 Ruban paper-orientation geometry and verified against the upstream A007 manifest. This is **not the author's unreleased, slightly-perturbed original trajectory**, and **not an E010 atlas record**. The public source is A007-v0.1.1; the bridge to an E010 versioned consumer export is optional and checked separately.

## Implemented dynamics

- **Numerical model**: midpoint regularized Biot–Savart over a closed T(2,3) filament, plus Ruban's curvature-binormal local-induction term.
- **Dimensionless published coefficients**: R0=1, B0=0.154, Gamma=2π, δ=0.05, Λ=1.4+ln(200)/2; ξ=exp(-Λ) is distinct from δ.
- **Source fidelity**: original vertex ordering; uniform coordinate normalization from R0=78; exact integer-stride subsets N64, N128, N256; no unreported remeshing.
- **FULL**: same final model time T=0.01, spatial N=[64,128,256,512] at dt=0.0005, temporal dt=[0.001,0.0005,0.00025] at N128; eta=[0.0001,0.0005,0.001] perturbations.
- **G10**: full Heun trajectories, not only a static kernel. Actual Python/NumPy FP64, C++17/pybind11 FP64, Intel Arc XPU FP32 or NVIDIA CUDA FP32; two of three genuine framework backend categories needed for G10, AND separately G19 requires a genuinely executed GPU trajectory for the stronger user two-path validation standard. GPU only counts when an accelerator actually executes. Absent Intel XPU/CUDA is G19 UNRESOLVED/NOT_RUN, not PASS.
- **Read-only A/B**: SHA256-verified v0.2.0 FULL run reanalysis. No fitting or retargeting to q=2.52.

This test is **not 3D Euler material-vorticity dynamics**. There is no certified long-time stability, vortex core deposition, reconstruction of topological conservation, free preferred periodic separation, or coupled scale hierarchy. Numerically decreasing discretization errors do not prove these physical claims.

## Windows installation (create only)

Extract this ZIP elsewhere and run from the extracted `A076_Ruban_Dynamics_v0.3.0` directory:

```bat
set "WB=C:\workspace\projects\SST-Workbench"
set "SST_PYTHON=%WB%\.venv\Scripts\python.exe"
set "FRAMEWORK=%WB%\06_templates\SST_Falsifier_Framework\SST_Falsifier_Framework_v1.1.0_RC2"

"%SST_PYTHON%" create_instance.py ^
  --framework "%FRAMEWORK%" ^
  --catalog-id A076 ^
  --version v0.3.0 ^
  --destination "%WB%\01_research\A_falsifiers\A076_finite_core_spectral_abc\A076-v0.3.0"
```

Use the actual Python interpreter that has `numpy`, `pytest`, `pybind11`, `setuptools`, and optionally Intel XPU `torch` or CUDA `torch`. The compiled native module is **instance-local**. Do not share one `.pyd` between Python ABI versions.

To add an independently pinned E010/PKLSA geometry **source comparison** before FREEZE, supply both `--dataset C:\...\verified_export` and `--records <every-exported-record-id>`. This is optional; without it G7 stays unresolved, never faked. The default genuine Ruban geometry is pinned from A007.

Inside the freshly created version directory:

```bat
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd ATLAS_VERIFY
run_all.cmd FREEZE
run_all.cmd BASIC
run_all.cmd FULL
```

`ATLAS_VERIFY` only checks the existing adapter configuration; it does not qualify physical dynamics. `FREEZE` must happen after all source selection. Do not edit frozen sources; new science requires a new version. Native preflight should build `_sst_native` with `ruban_evolve`; missing the new method blocks its G10 route (no fallback).

## Scientific results and status

The following results were measured locally in this authoring environment **on Python CPU only** using the bundled A007 seed. They are **not** Framework FULL/Windows certification:

- FULL spatial aligned errors: N64→128 ≈ 0.00132185; N128→256 ≈ 0.000809549; N256→512 ≈ 0.000365320 (monotone SCREEN only, asymptotic spatial convergence still UNRESOLVED).
- FULL temporal aligned errors: dt 0.001→0.0005 ≈ 2.99189e-6 and dt 0.0005→0.00025 ≈ 7.47662e-7.
- Short-time perturbation gain at T=0.01 ≈ 1.039 for the predeclared mode-5/7 perturbations. Not a long-time instability exponent.

These values certify neither the model's physical validity nor independent GPU/native execution. The produced `AUTO_BACKEND_MATRIX.json` in the local user's FULL run is the authority for executed code paths.

## Output contract

The framework creates `finite_core_spectral_abc_v0.3.0-outputs` with `abc_science/PRIOR_FULL_REAUDIT.json`, `abc_science/RUBAN_DYNAMICS.json`, `abc_science/ABC_VERDICT.json`, `abc_science/GPU_DYNAMICS_EVIDENCE.json`, full backend evidence, gate ledger, checksum manifests, 16-section scientific PDF and per-run BLIND ZIP/SHA-256. Previous result roots are archived, not overwritten. G9 reveal stays deferred.

## Sources

- V. P. Ruban (2018), *Long-Lived Quantum Vortex Knots*, JETP Letters 107, 307–311, DOI: https://doi.org/10.1134/S0021364018050120.
- P. G. Saffman (1992), *Vortex Dynamics*, Cambridge University Press, ISBN 9780521420587.
- A007 Ruban T(2,3) paper-orientation 1024-point geometry, local upstream manifest (2026).
- A076-v0.2.0 FULL BLIND archive (2026-11-07), included unchanged.
