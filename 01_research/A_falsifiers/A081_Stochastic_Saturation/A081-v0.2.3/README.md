# A081-v0.2.3 — Stochastic Saturation Falsifier (patch release)

**Status: DEVELOPMENT / SCIENTIFIC_VERDICT = UNRESOLVED.**
This version corrects the v0.2.2 Python `N > 96` blocker and supports strictly verified reuse of successful prior computations. **No new Python/Intel Arc/CUDA Euler calculation was performed during release construction.**

## Scientific objective (unchanged)

The O'Hara et al. (2026) saturation profile is a *candidate observable-level fit*:

\[
Q(t)=Q_{\rm sat}(1-\exp(-(t-t_0)/\tau)), \quad t_0=0,
\qquad Q(t)=[L_{\rm markers}(t)-L_{\rm markers}(0)]/L_{\rm markers}(0).
\]

Here `Q` measures **passive-marker polygonal length change**, **not electric charge**, and the marker set is **not demonstrated to be a material vortex core**. A convergent fit cannot, by itself, certify SST, trefoil stability or Euler vorticity conservation at the material-core level.

## Pinned external sources — unchanged

- `SST_EULER_GENERATOR`: **EulerTrajectoryResolutionGenerator_v0.4.0** (SHA-256-pinned generator source).
- Framework: **Canonical v1.1.2**, 163-file framework freeze verification.
- `SST_A075_ROOT`: **A075-v0.2.9** (Ruban `T(2,3)` initial seed, Euler provider). A075-v0.2.14 is a separate Gauss–Newton research addon, not a drop-in replacement.
- The upstream Python `resolver.run` still uses a historical output folder named `EulerTrajectoryResolutionGenerator_v0.2.0-outputs`. Its hashed source in v0.4.0 remains authoritative; do not rename its generated files or rewrite upstream code.

Neither generator nor A075 sources are bundled. See `configs/PROVENANCE_PINS.json`.

## New in v0.2.3

1. Python runner appends `--allow-large` **only** when `grid > 96`, and only after A081's explicit `--confirm-cost` gate. `grid <= 96` receives no override. The GPU command is unchanged.
2. `--resume-from PREVIOUS.zip` reuses independently verified previously completed **PASS** backend data. Reuse requires the matching `.zip.sha256` sidecar, exact ensemble/scenario and source fingerprints, provider manifests and trajectory hashes. Invalid reuse blocks **before any new solver invocation**. A reused result is explicitly tagged `REUSED_VERIFIED_PREVIOUS_SOLVE` with archive/run/trajectory provenance. It never masquerades as a new execution.
3. Tests use a short, isolated temporary staging path on Windows; the true long-path protection is retained. The Windows `pytest` regression in v0.2.2 is not hidden by disabling the safeguard.
4. The parser recognizes the new resume argument, retains strict independent Python and Arc-or-CUDA backends, and keeps all physical gates conservative.

## Windows installation and execution

Extract this ZIP as a **new** sibling `A081-v0.2.3` directory, preserving `A081-v0.2.2` and its output ZIPs. From Command Prompt:

```bat
set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
set "SST_EULER_GENERATOR=%SST_WORKBENCH_ROOT%\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0"
set "SST_A075_ROOT=%SST_WORKBENCH_ROOT%\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.9"
set "A081_OUTPUT_BASE=..\A081-v0.2.3_outputs"
set "A081_WORK_BASE=C:\a081w"
cd /d "%SST_WORKBENCH_ROOT%\01_research\A_falsifiers\A081_Stochastic_Saturation\A081-v0.2.3"
python -m pytest -q tests
python -m src.workflow --suite convergence --gpu arc --plan
python -m src.workflow --suite convergence --gpu arc --preflight
```

If the source-pinned Intel Arc machine has the previous incomplete run at the original sibling output location, **resume without recomputing successful levels**:

```bat
run_all.cmd arc convergence CONFIRM "..\A081-v0.2.2_outputs\A081-v0.2.2-20261112T074025630346Z.zip"
```

The sidecar `A081-v0.2.2-20261112T074025630346Z.zip.sha256` **must be in the same folder**. The previous full archive has 5 independently verifiable PASS backends: Python+Arc at N=64 and 96, and Arc at N=128. The **first missing calculation** will be Python at N=128 (with `--allow-large`). Later scenarios continue if that and parity pass. Only run this command once memory, GPU availability and the expense of the remaining matrix are acceptable.

Alternative Python CLI with explicit cost approval:

```bat
python -m src.workflow --gpu arc --suite convergence --confirm-cost --resume-from "..\A081-v0.2.2_outputs\A081-v0.2.2-20261112T074025630346Z.zip"
```

For NVIDIA substitute `cuda`, but **do not** attempt to reuse an `arc` run as `cuda` evidence: mismatched backend is a hard block. For a fresh run (without prior evidence): `run_all.cmd arc convergence CONFIRM`. `run_all.cmd arc smoke` remains an inexpensive diagnostic and cannot qualify physics. High-resolution `qualification` includes N=416,448,512 and may exceed machine memory.

**Output location:** by default `../A081-v0.2.3_outputs/A081-v0.2.3-<UTC_RUN_ID>.zip` plus `.zip.sha256`. All computations use separate short working storage (`A081_WORK_BASE` or system temporary `a081w`) and each run is immutable. `run_all.cmd` uses arg 4 as an optional previous ZIP and arg 3 as the literal `CONFIRM`.

## Gates / interpretation

| Gate | Requirement | v0.2.3 release status |
|---|---|---|
| G0 | Generator/Framework/Ruban exact source identity | Must be checked on workstation |
| G1 | Actual or hash-verified reused Python reference Euler | NOT_EXECUTED for v0.2.3 release |
| G2 | Actual or hash-verified reused Arc/CUDA Euler | NOT_EXECUTED for v0.2.3 release |
| G3 | Time/seed-matched parity, recomputed for resumed trajectories | NOT_EXECUTED |
| G4 | Conservation diagnostic, both backends | NOT_EXECUTED |
| G5 | Spatial/temporal Q convergence, core/box sensitivities | NOT_QUALIFIED |
| G6 | Repeated nonlocal interaction event screen | NOT_EVALUATED |
| G7 | **Material vorticity / topology** | NOT_IMPLEMENTED |
| G8 | Official Framework certification | NOT_EXECUTED |
| G9 | Exponential saturation claim | NOT_EVALUABLE |

The existing v0.2.2 `N=64/96/128` numerical values are historical evidence, not newly generated results here. An `N=128` GPU result exists; the original Python N=128 failed **before executing** because `--allow-large` was missing. This patch is not a scientific resolution upgrade.

## References

```latex
\bibitem{OHara2026}
T. F. O'Hara, A. C. Barnes, J. W. E. Drewitt, N. C. Dawes,
and K. L. Aplin (2026),
"It takes two to tribo: Stochastic charge evolution in repeated binary
collisions of acoustically levitated particles,"
Physical Review E 114, 045409. https://doi.org/10.1103/p9zp-hf26

\bibitem{Thomson1869}
W. Thomson (Lord Kelvin) (1869), "On Vortex Motion,"
Transactions of the Royal Society of Edinburgh 25, 217--260.
```
