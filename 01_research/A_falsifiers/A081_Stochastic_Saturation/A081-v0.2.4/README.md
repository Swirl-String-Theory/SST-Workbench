# A081-v0.2.4 — Stochastic Saturation Falsifier (G5 gatepatch)

**Status: DEVELOPMENT; PHYSICS = UNRESOLVED.** This release changes only numerical *gate interpretation* and the ability to audit already archived evidence, not the Euler equations, Ruban source, generator or GPU kernels.

## v0.2.4: temporal rung orientation fix

`src/suite.py` sorts time steps in ascending order `0.001, 0.002, 0.003`, i.e. **fine → medium → coarse**. In v0.2.3 the generic screen was incorrectly applied to the coarse pair `0.002/0.003`. The corrected temporal screen tests the **fine pair** (`0.001/0.002`) and checks whether its maximum Q discrepancy is less than the coarse-pair discrepancy (`0.002/0.003`), with the existing 5% normalized-discrepancy threshold. Spatial, core, and box evaluations are unchanged.

This is an engineering screen only, not a measured convergence order or a physical stability proof. `Q(t)=[L_marker(t)-L_marker(0)]/L_marker(0)` remains passive-marker polygon length, not electrical charge or a certified material vorticity core. The candidate fit `Q(t)=Q_sat[1-exp(-(t-t0)/tau)]` remains unqualified.

## Immutable evidence reanalysis (no Euler or GPU required)

From the new sibling folder `A081-v0.2.4`, with the prior complete-run ZIP and its adjacent `.zip.sha256`:

```bat
python -m pytest -q tests
python -m src.gate_recheck --archive "..\A081-v0.2.3_outputs\A081-v0.2.3-20261112T083817451370Z.zip"
```

The recheck validates the previous archive SHA-256 and internal CRC; checks *every* solver manifest, output-file SHA-256, scenario, backend and trajectory SHA-256; then independently recomputes G5 from the existing recorded trajectories. It writes the new **separate** archive:

```text
../A081-v0.2.4_outputs/A081-v0.2.4-<UTC_RUN_ID>.zip
../A081-v0.2.4_outputs/A081-v0.2.4-<UTC_RUN_ID>.zip.sha256
```

Inside: `result_ledger.json`, `gate_patch_summary.md`, `original_ledger_sha256.txt`, and `A081_Stochastic_Saturation_v0.2.4_G5_RECHECK_REPORT.pdf`. The old archive is never edited. Reanalysis does **not** recheck external source files available only on the user workstation, prove historical GPU execution afresh, or rerun framework parity. These remain prior evidenced properties; this tool only independently verifies archived provider data and recalculates G5.

Expected with the provided 12-Nov-2026 complete `v0.2.3` archive: 18/18 prior backend results verified, temporal `SCREEN_PASS` for Python and Intel Arc, spatial `NOT_RESOLVED` for both; G5 `NOT_QUALIFIED` because of insufficient finite-core resolution. Physical verdict: `UNRESOLVED`.

## Option: normal dual backend workflow (new solver calculations)

Windows CMD with original external sources pinned:

```bat
set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
set "SST_EULER_GENERATOR=%SST_WORKBENCH_ROOT%\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0"
set "SST_A075_ROOT=%SST_WORKBENCH_ROOT%\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.9"
set "A081_OUTPUT_BASE=..\A081-v0.2.4_outputs"
set "A081_WORK_BASE=C:\a081w"
cd /d "%SST_WORKBENCH_ROOT%\01_research\A_falsifiers\A081_Stochastic_Saturation\A081-v0.2.4"
run_all.cmd arc smoke
```

The full suite is expensive and **requires** literal cost confirmation:

```bat
run_all.cmd arc convergence CONFIRM
```

For CUDA use `cuda`. A CUDA device that is unavailable or not actually executed is **never PASS**. For full-suite reuse of independently verified previous evidence:

```bat
run_all.cmd arc convergence CONFIRM "..\A081-v0.2.3_outputs\A081-v0.2.3-20261112T083817451370Z.zip"
```

`--resume-from` in the full workflow is distinct from the offline-only `src.gate_recheck` and may perform new Euler solves for missing scenarios. Do not use the full workflow when only reassessment is desired.

## Pinned sources and gates

- Euler Trajectory Generator **v0.4.0**, Canonical Framework **v1.1.2** (163-file source freeze) and Ruban **A075-v0.2.9** are unchanged; their sources are not bundled.
- G0–G4 historical results from v0.2.3 are not relabeled as fresh v0.2.4 executions.
- G5: temporal order corrected; spatial unqualified until adequately resolved.
- G6: no sufficient repeated nonlocal interactions; G7 material vorticity NOT_EXECUTED; G8 official Framework certification NOT_EXECUTED; G9 saturation NOT_EVALUABLE.
- Do not equate agreement of Python and Arc marker trajectories with independent validated material Euler vortex-core dynamics.

## Primary citation (copy-ready LaTeX)

```latex
\bibitem{OHara2026}
T. F. O'Hara, A. C. Barnes, J. W. E. Drewitt, N. C. Dawes,
and K. L. Aplin (2026),
"It takes two to tribo: Stochastic charge evolution in repeated binary
collisions of acoustically levitated particles,"
Physical Review E 114, 045409.
https://doi.org/10.1103/p9zp-hf26
```
