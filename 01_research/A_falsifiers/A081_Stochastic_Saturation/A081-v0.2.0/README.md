# SST Stochastic Saturation Falsifier v0.2.0 — Canonical-Euler bridge

**Status: DEVELOPMENT, source-integrity-ready / physics NOT_EVALUATED locally.** This is a new version of the v0.1.0 standalone filament pilot. It **does not silently replace** existing Workbench families, nor claim v0.1.0's simulation was an Euler or Ruban run.

## Exact source integration

- **Euler Trajectory Resolution Generator v0.4.0** (genuine local `resolver.run` CPU Python/NumPy FFT; genuine `resolver.gpu_run` Intel Arc XPU). File SHA256 pins in `configs/PROVENANCE_PINS.json` are taken from the source files located on the user's Google Drive; modified sources fail closed.
- **Canonical Framework v1.1.2** is resolved and ALL **163** frozen files are validated through the generator's unmodified `framework_bootstrap.resolve_framework_root()`. This pipeline additionally calls `sst_falsifier.backend_contract.parity_gate` from that validated runtime. This **does not by itself execute official Framework FREEZE/BASIC/FULL/CERTIFY**; those remain NOT_EXECUTED until an instance is registered and qualified.
- **A075 Ruban trefoil**: pinned `experiment/ruban.py` + `experiment/euler3d.py`, and its verified `inputs/ruban_t23/<PRIMARY>` seed selected by A075's own source. No analytic substitute or donor re-use.
- **CUDA optional port**: invokes v0.4.0 `resolver.gpu_core.TorchField` scientific GPU kernel on a genuine NVIDIA CUDA device. The unmodified upstream `resolver.gpu_run` only exposes Intel XPU and a CPU test, so CUDA is a *new wrapper*, not an upstream-certified generator mode.
- The wrapped generator is **spectral periodic Euler + passive advected markers**, *not* material-vortex tube tracking, and not an exact replica of the original Ruban filament stability study.

## Mandatory two validations — never substitute device probes

1. Python/NumPy genuine Euler reference (`py`, not a synthetic surrogate).
2. Exactly one full scientific GPU evolution: Intel **Arc XPU** (`arc`) or **NVIDIA CUDA** (`cuda`); GPU initial-field computation on CPU is permitted but GPU Euler RHS/stages and tracer advancement must run on device.

The program exits `3` and records `BLOCKED` when either provider is unavailable, incorrectly pinned, did not actually execute, or fails parity. **Do not report source/preflight/synthetic tests as a second numerical backend.**

The *actual* current Intel generator computes its full spectral Euler RHS in FP32/complex64, and optionally compensated DD32 **tracer-coordinate addition only**. The CUDA wrapper uses the same numerical method, likewise FP32/complex64, not native double Euler. Full FP64 Euler parity / material-core certification are separate unresolved future gates.

## Windows installation

Only use the existing project-local Python environment with correct `torch.xpu` (Arc) or `torch.cuda` (CUDA) wheel, SciPy, NumPy, pytest, and ReportLab. Never install a CPU-only wheel over an XPU build.

C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A081_Stochastic_Saturation\A081-v0.2.0>set "SST_EULER_GENERATOR=C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0"



```bat
set "SST_EULER_GENERATOR=%SST-Workbench%\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0"
set "SST_A075_ROOT=C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.9"
python -m pip install -r requirements.txt
run_all.cmd arc
```

For a CUDA NVIDIA GPU:

```bat
run_all.cmd cuda
```

**Use the actual folder path for the generator** (discover it in your current Workbench; no invented catalog path). You can plan/preflight source identity without running the solver:

```bat
python -m src.workflow --generator "%SST_EULER_GENERATOR%" --a075 "%SST_A075_ROOT%" --gpu arc --plan
```

`configs/pilot.json` controls a *cheap smoke test*: grid 32, t_end 0.02, dt 0.002, 64 traced markers. Note: grid 32 resolves Ruban minor radius 77/500 by **0.4928 nominal cells**, ~0.3285 retained-spectral cells. The minimum physical core criterion of 4 cells requires **N >= 260** in the L=10 box (larger for retained-spectral resolution). **The default is deliberately not scientifically qualified.**

Outputs are immutable timestamped folders `../SST_Stochastic_Saturation_v0.2.0-outputs/<timestamp>/`, with separate `reference.log`, `gpu.log`, actual raw generator results, and `result_ledger.json`. Source and run hashes are preserved. The script does not overwrite earlier runs.

## Falsifier: equation and tests

The O'Hara et al. (2026) equation is repurposed **only as a statistical candidate**, with a fixed `t0=0`:

```
Q_SST(t) = [L_markers(t) - L_markers(0)] / L_markers(0)
Q_candidate(t) = Q_sat * [1 - exp(-t/tau)]
```

`L_markers` is polygon length of a closed set of passively advected tracers initially sampled from the Ruban seed. It is NOT guaranteed to be the physical vorticity centreline. `Q` is dimensionless, NOT electric charge, not conserved circulation. Checks compare zero, linear, quadratic, and exponential models by chronological held-out RMSE and AICc; test nonlocal approach events (without calling them physical collisions). Raw data, original field energy drift, unique seed checksum, and matched physical times are provenance gates.

Falsification claims require: 2 actual independent backend executions with parity, material-core transport diagnostics, spatial/temporal/core/box convergence, conserved quantities, at least 3 nonlocal re-encounters, and independent held-out support or rejection of saturation. Until those gates close, status = UNRESOLVED; neither a fit nor non-fit is evidence that SST is confirmed/falsified.

### Citation

```latex
\bibitem{OHara2026}
T. F. O'Hara, A. C. Barnes, J. W. E. Drewitt, N. Croll Dawes,
and K. L. Aplin (2026),
"It takes two to tribo: Stochastic charge evolution in repeated binary
collisions of acoustically levitated particles,"
Physical Review E 114, 045409. https://doi.org/10.1103/p9zp-hf26

\bibitem{Thomson1869}
W. Thomson (Lord Kelvin) (1869), "On Vortex Motion,"
Transactions of the Royal Society of Edinburgh 25, 217--260.
```

**Release note:** This ZIP ships this v0.2.0 integration harness (and tests), but does NOT duplicate or rewrite the 163-file framework or the frozen Euler source tree. It resolves the exact installed source at runtime and requires the matching Ruban input dataset. Official Framework integration status is **bridge integrated / official stages not executed**. Read `docs/VALIDATION_POLICY.md` for exact stop criteria.