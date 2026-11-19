# SST7 v0.2.0 validation ledger — build-host status

Local source package generated and basic tests executed. **No official pinned A075/A077/ETG source trees or Intel Arc device exist in this container**, so all such backend runs are marked `NOT_EXECUTED` or `BLOCKED` and no physical SST gate is promoted.

## Actual test evidence

- 7 deterministic `unittest` checks: analytic Ruban geometry and documented 77/500 coefficient, regularized ring axial velocity, circulation sign reversal, short-run impulse diagnostic, rigid leapfrog counting threshold, pressure source algebra, missing GPU artifacts fail-closed, and blind SHA refusal. The tests are numerical engineering checks, not a physical validation campaign.
- One blind 7-case source-model screening using generated *model* seeds with source SHA and frozen private reveal, later smoke-test; the output verdict is `INDETERMINATE` for physical SST claims.
- Official `SST_WORKBENCH_ROOT` source preflight performed on build host: roots missing, so CPU Euler and Arc XPU remain not run. This does NOT invalidate the Windows-target script; it means science evidence must come from the target machine.
- Prior v0.1.2 geometry results (49 case source dataset) are referenced but not claimed as re-executed by this new package.

## Known limits requiring next qualification

- Ruban formula produces an *analytic reconstruction* of the published nominal B0, not the author's undisclosed perturbation or original trajectory.
- Gaussian deposition introduces a new physics-model initial state; prove numerical source/energy balance before using it to argue material stability.
- Leapfrog two-ring field identification currently exports unlabelled toroidal-vorticity maxima, **not** Lagrangian material-vorticity tube labels; thus physical leapfrog remains unresolved.
- The present pilot n=48 sigma=0.42 box=10 fails the 4-retained-cell core-width recommendation and is screening only.
- Framework 1.1.2 source freeze certifies technical source provenance, **not** a physical Euler computation.
- Spectral/full-field GPU and CPU use distinct precisions; mismatch must be reported and cannot be erased by choosing a reference after seeing results.
- Classifying normalized self-converged pressure (reconstructed from the same velocity) as independent support would be circular and is explicitly forbidden.

## Correct release path

Use `run_all_smoke.cmd` to check the lightweight Python path first; use `run_all.cmd` on the Windows workstation with working Intel Arc torch.xpu environment for actual backend executions; use `run_all_extended.cmd` for quantitative source/core/time/box tests. Output evidence must be evaluated before any status change.
