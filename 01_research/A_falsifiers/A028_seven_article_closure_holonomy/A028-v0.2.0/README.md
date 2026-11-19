# SST Seven-Article Closure, Ruban and Leapfrogging — v0.2.0

**Scientific status: DEVELOPMENT / PHYSICAL CERTIFICATION NOT RUN ON THE AUTHOR'S HARDWARE.**

This is the next independently versioned falsifier after v0.1.2. It retains the original v0.1.2 geometry/parsing/native source in the same package (optional legacy geometry runners), and adds **real computed** geometry-sensitive dynamics rather than fabricating `.field.npz` or `.phase.npy` from static curves.

## What it actually investigates

**S0 — Ruban candidate:** a source-traceable analytic T(2,3) trefoil with R0=1, B0=77/500. It is a reconstruction, not the author's original unpublished vertex list or perturbation.

**S1 — two coaxial unknots:** same-sign and opposite-sign circulating finite-core regularized rings (in separate SI-unit filament controls). The initial same-sign pair is a **leapfrog candidate**, not an established periodic orbit.

**S2 — coupled tests:** Ruban + one unknot, Ruban + two unknots, and reversed-circulation control, with no silent geometric remeshing or damping.

**S3 — 3-D Euler field:** pin and import actual *Euler Trajectory Generator v0.4.0* source plus *Canonical Framework v1.1.2* (163-file freeze), frozen A075 Euler Ruban source, and optionally frozen A077. One genuine NumPy/SciPy FP64 CPU solver and one genuine Intel Arc `torch.xpu` FP32 spectral Euler solver run with equal initial conditions/time grid. The new `mixed_euler.py` injects additional 3D smooth tube vorticity into these unchanged solver kernels; no fictional import or GPU emulation.

**S4 — pressure diagnostic:** compute full 3D vorticity and strain from an evolved field; reconstruct a *periodic* pressure solution. Since this pressure is reconstructed from the same velocity, pressure-Poisson agreement is an **identity/numerical validation**, not an independent pressure measurement or proof of gravity.

## Before anything scientific

The 49 static geometry cases from v0.1.2 are already geometry-prequalified. That does not establish hydrodynamic stability. v0.2.0 upgrades the work to the explicit question:

> Does fully coupled, finite-core, incompressible Euler evolution of an initially Ruban-like trefoil plus coaxial ring/unknot tubes reduce its perturbation growth or produce a persistent jointly moving structure, compared with the isolated trefoil and other orientation/separation controls? And can two isolated unknots exhibit *material-vorticity* leapfrogging rather than mere tracer order exchanges?

No response is promoted to physical PASS before independent multi-grid, multi-dt, core-width and domain-size tests, actual GPU execution, material-core identity, energy/impulse/helicity ledgers, and an operational criterion for repeated cycles.

## Windows quick start

From the extracted folder:

```bat
run_all_smoke.cmd
```

This executes 7 deterministic regression tests, a small *model-only* blind/reveal campaign, and a local source preflight. It requires no GPU and **does not run full Euler**.

To execute both CPU and Intel Arc real Euler paths:

```bat
set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
rem Auto-discovery searches the Workbench, or pin paths directly:
rem set "SST7_ETG_ROOT=C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0"
rem set "SST7_A075_ROOT=C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.9"
rem set "SST7_A077_ROOT=C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A077_Electron_Layer_Leapfrogging\A077-v0.1.2"
set "SST7_GPU_PYTHON=C:\workspace\projects\SST-Workbench\.venv-a075-xpu\Scripts\python.exe"
run_all.cmd
```

`SST7_GPU_PYTHON` **must** point to a real XPU-enabled PyTorch environment. Neither `run_all.cmd` nor the scientific package will replace it with a CPU wheel. On a machine without verified A075/ETG source or Intel Arc GPU, the corresponding stage remains **NOT_EXECUTED** and exits with error code 3, retaining the blind CPU screen. If a previous model run already exists and only the external environment was missing, use `run_euler_only.cmd` rather than altering the frozen blind snapshot.

For the multi-axis follow-up (computationally expensive):

```bat
run_all_extended.cmd
```

The extended stage uses an explicitly recorded spatial/temporal/core/box ladder, and **still cannot certify** finite-core Euler until the smaller core widths are sufficiently resolved. Running more steps does not turn passive tracers into material vortex labels.

## Exact source pinning and evidence ceiling

Official v0.4.0 `resolver.run`, `resolver.gpu_run`, `resolver.adapters.Adapter`, `resolver.gpu_core.TorchField` and `framework_bootstrap.resolve_framework_root()` are imported/executed **from the installed source**. The original framework, A075 and A077 are untouched; **no source payload is falsely represented as embedded**. Source SHA-256 values from ETG's `resolver.adapters` are in `sst7_physics/external.py`. Release-source hashes, binary GPU evidence and final time must be checked before interpreting parity.

The official v0.4.0 GPU pathway uses FP32 spectral Euler. Its optional DD32 implementation improves **tracer positions only**, not spectral Euler arithmetic. The framework v1.1.2's CUDA FP64 tests are separate from the actual ETG v0.4.0 GPU Euler; this package does **not** claim that its Euler XPU path is FP64 or that CUDA Euler has run. A077's `toroidal_plus` scenario is an additional control, **not** proof that those tracers are two leapfrogging material rings.

## Physics dimensions

- Ruban seed is normalized with `R0=1`, `Gamma=2*pi`, `B0=0.154`, and **filament** regularizer `delta=0.05`. Local induction coefficient is `(Lambda + log(delta))/2 = 0.5267132048600136`.
- The physical-unit isolated ring model has `R=0.070 m`, `Gamma=0.002 m²/s`, `a=0.0015 m`, initial z-positions ±0.015 m. It is a regularized **filament** control, not 3D Euler.
- In mixed 3D Euler, the independent Gaussian vorticity width `sigma=0.42` (solver R0 units by default) is deliberately **not** equated with Ruban's 0.05 regulator or derived xi=0.017437.
- The mixed solver's `p` and `rho_f=1` are **nondimensional solver variables**. No conversion to Pa or matching to SST canonical rho_f is asserted without a separately derived dimensional scale.
- Physical `t` means the solver evolution parameter. An operational Swirl Clock `tau` cannot be inferred from a trajectory order swap.

## Blind protocol

`python -m sst7_physics.campaign prepare --profile pilot --out <new_path>` freezes case geometry, core, circulation and thresholds before any scoring. It creates opaque HMAC case IDs; the private mapping is separate from `blind/`. The balanced train/holdout split uses only opaque IDs and is fixed before scoring.

Then:

```text
python -m sst7_physics.campaign score --out <path>
python -m sst7_physics.campaign reveal --out <path>
python -m sst7_physics.campaign archive --out <path>
```

`*_BLIND.zip` never contains reveal keys. `*_REVEALED.zip` holds private mapping separately and is never used to choose the scoring criteria. **Geometry and circulation parameters remain recognizable in raw numeric inputs**; hence this is label-blinding, not an entirely information-theoretic blinded experiment.

## Expected output structure

```text
../SST_7Article_Closure_Holonomy_Blind_Falsifier_v0.2.0-outputs/
    blind/preregistration.json
    blind/cases/C....npz
    blind/results/C..../raw_history.npz
    blind/results/C..../metrics.json
    blind/results/opaque_scoring.json
    blind/freeze.sha256
    private/REVEAL_MAPPING.json
    revealed/revealed_summary.json
    official_euler/a075/python_fp64/...
    official_euler/a075/intel_xpu_fp32/...
    mixed_Euler/ruban_plus_two_unknots/cpu/...
    mixed_Euler/ruban_plus_two_unknots/xpu/...
    mixed_Euler/leapfrog_pair/cpu/...
    mixed_Euler/leapfrog_pair/xpu/...
    volume_fields/a075_t0000.field.npz
```

Output archives and `.sha256` are produced in the parent directory; a separate Euler evidence archive contains actual engine/field evidence, not private reveal keys.

## Limits explicitly not satisfied at source release

1. A GPU run was **not executed here**; this container has no Intel XPU and does not have the complete official source trees. The locally executed tests validate the Python model and blind ledger only.
2. The coupling of newly initialized Gaussian tubes to A075 is a new SST7 research initial condition, not a claim that Ruban published the same combination.
3. Material tubes can merge/reconnect in a resolved 3D field; the passive seed markers do not track material core labels. Vorticity-density peak detection is descriptive, not complete tube identity.
4. Large-grid, independent core-shape, box and fixed-final-time numerical convergence is still required. The pilot grid `n=48` with `sigma=0.42` and `box=10` has only `sigma/dx≈2.016` and `(2/3) sigma/dx≈1.344` retained cells: **not certified**.
5. No operational time-dilation law, photon mode, emergent metric, gravity, or quantum scale is inferred from these numerical outputs.

See `STUDY_PROTOCOL.md`, `VALIDATION_v0.2.0.md` and `canon_patch/RESEARCH_GATES_v0.2.0.tex`.

## Mandatory coupled controls (v0.2.0)

`run_all.cmd` now executes all seven 3D scenarios on both backend paths and requires `mixed_Euler/COMPARISON.json` with all 14 scenario/backends present. These are short **screening runs**, not sufficient for a physical stability claim; true stability requires a perturbation ensemble, sufficient core width and material tube tracking.
