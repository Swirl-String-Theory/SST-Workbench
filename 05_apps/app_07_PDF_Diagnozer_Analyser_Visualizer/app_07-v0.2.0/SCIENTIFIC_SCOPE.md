# Scientific method and evidence contract — Euler3D Post-Hoc Diagnoser v0.1.0

## Input authority

Current run `config.json`, `result_ledger.json`, `diagnostics.json`, `provenance.json` and exact XYZ seed, plus optional externally provided already-audited field comparisons. REPORT_ONLY packages export only sampled diagnostics and are **not field data**. Historical `0.2.2` and `0.2.3` archives are eligible for retrospective analysis; a successful adapter import from `0.2.1` does not establish that the GUI Euler solver invoked that adapter.

## Governing equations and method identification

Continuum Euler: `d_t omega = curl(u cross omega)`, `div u=0`, with `u=curl(A)` and `-Laplace A=omega`. The implemented code uses a zero-padded **2N** FFT/finite-difference operator with Gaussian regularization `epsilon=0.35h`, and an independently specified continuum centerline Gaussian width `sigma`. It is not the full Vico-Greengard-Ferrando method. Use the reference implementation only as reference; do not rewrite historical results.

## Data sufficiency policy

| Evidence | Permitted claim | Forbidden automatic inference |
|---|---|---|
| SHA256 of seed | Identical source seed file | Physical stable knot |
| Source run ledger | Reported run completion and parameters | Independent verifier executed |
| `report_only.zip` | Retrospective scalar graphs and status | Full 3D field parity |
| Raw NPZ + `--audit-fields` | Limited field L2 re-evaluation and 3D slices | Fluid-physics certification |
| Multiple same-dt N runs | Consistent initialization trend | Numerical spatial order without pairwise field comparison and independent time convergence |
| Short time steps and small drifts | Diagnostic screening | Intrinsic resonance, confinement or particle mass |

## Gates

G0 metadata integrity; G1 seed exactness; G2 ring reference; G3 projected initial vorticity; G4 independent spatial convergence; G5 temporal convergence; G6 core/box/kernel; G7 energy closure; G8 independent CPU/GPU actual field parity; G9 material topology and stability; G10 certified synthesis. Only executed gates can pass. Other claims are UNRESOLVED, NOT_EXECUTED, or BLOCKED.

## Proposed validation matrix (not executed here)

Keep `Lbox`, `sigma`, circulation, fluid density, source seed, final time, initial state and discrete operator family fixed while varying N. Repeat time with `dt,dt/2,dt/4` at a fixed N. Keep physical `h=Lbox/N` fixed while varying Lbox in a separate domain study. Vary sigma separately only after establishing convergence for each sigma. For a physically consistent very-high-N run, gate memory, CPU and GPU vendor library precision before promoting statuses.

## Dimension checks

`rho_f [kg m^-3]`, `u [m s^-1]`, `omega [s^-1]`, `Gamma [m^2 s^-1]`, `E [J]`, `H [m^4 s^-2]`, `Z [m^3 s^-2]`, `B*=L integral kappa^2 ds [1]`. Default GUI units are solver-normalized and are not automatically SI calibrated.

## Evidence ceilings and uncertainties

A fully graded research report may still close no physical gate. Distinguish *input source provenance*, *software API integration*, *benchmark parity*, *spatial/temporal accuracy*, *physical model validity*, and *SST-specific interpretation*. Report uncertainties instead of retrofitting constants or topological mass assignments.

## Matched configuration precision

Float parameters (box, sigma, circulation, density, dt cap, final time) are rounded to 7 decimals for cross-backend cohort identity; this acknowledges FP32/FP64 serialization differences and cannot be used to merge physically distinct configurations with differences above this tolerance. Seed SHA-256 and geometry names must still match. Raw unchanged values remain in the run inventory.
