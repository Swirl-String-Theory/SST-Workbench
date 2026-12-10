---
name: Ruban v042 Constraints
overview: Host A088-v0.4.2 under A002 ruban_research_v042; enforce experiment contracts before science; restore true Thi_p via Octrope/Method B; ban thickness proxy from feasibility; complete independent energy differentiation; corrected S2/S3B; genuine trust-constr + ∇K root solve; independent baselines; conditional GPU/Euler.
todos:
  - id: v042-scaffold
    content: Scaffold ruban_research_v042; A088-v0.4.2; freeze contracts/manifest/budgets; catalog rebuild
    status: pending
  - id: p0-contract
    content: Experiment contract auditor + 10 negative substitution tests; block RE until PASS
    status: pending
  - id: phase-a-thickness
    content: Vendor Octrope/Method B; ban proxy from feasibility; R512/T300 + RE05 degeneration control
    status: pending
  - id: phase-b-gradK
    content: Direct energy differentiation; FD suite; DI/DJ; assemble and validate nabla K
    status: pending
  - id: phase-c-scans
    content: "Corrected S1/S2/S3B/S3C over full B0 in (0,1); dual degeneration; I_z identity; boundary+extrema; external continuous audit regression; RE05/RE06 not displaced"
    status: pending
  - id: phase-de-re
    content: Genuine trust-constr Branch R/T; RE06 nabla-K root solve; full history; classify FREE vs BOUNDARY
    status: pending
  - id: phase-f-baseline
    content: Immutable R512/T300/RING DYN-A; dtau ladder; SO(3)/SE(3); per-trajectory conservation
    status: pending
  - id: phase-gh-report
    content: Framework DD32 if Rosenhead; A080 pilot or BLOCKED; App07 PDF; COMPLETE; clean-room
    status: pending
isProject: false
---

# Ruban R0154 Research v0.4.2 — Nondegenerate Constraint Enforcement

## Frozen placement

- **Host:** [`ruban_research_v042/`](c:/workspace/projects/SST-Workbench/04_tools/A_geometry/4_A002_ridgerunner/ruban_research_v042/) (copy from v041; rename imports).
- **Outputs:** [`Outputs_Ruban/Ruban_R0154_Research_v0.4.2/`](c:/workspace/projects/SST-Workbench/04_tools/A_geometry/4_A002_ridgerunner/Outputs_Ruban/Ruban_R0154_Research_v0.4.2/).
- **Falsifier:** `A088-v0.4.2` pointer + hashes; update [`FAMILY.yaml`](c:/workspace/projects/SST-Workbench/01_research/A_falsifiers/A088_Ruban_Hydrodynamic_Selection_Principle/FAMILY.yaml); rebuild catalogs.
- **Immutable:** v0.4.0/v0.4.1 sources, outputs, archives unchanged.
- No Ridgerunner polish; no Canon threshold edits.

## Mandatory v0.4.1 findings (drive design)

| ID | Fact | v042 action |
|---|---|---|
| F01 | Edge \(DH\approx4.86367917188225\) | Keep regression |
| F02 | Full \(\nabla H\) agreement ~1e-15 externally | Implement direct energy differentiation + reproduce |
| F03 | [`polygonal_thickness_proxy`](c:/workspace/projects/SST-Workbench/04_tools/A_geometry/4_A002_ridgerunner/ruban_research_v041/independent_audit/biot_savart_reference.py) is invalid | Ban from S2/S3/feasibility/RE; keep as negative control only |
| F04 | RE05 eps~0.00248, near-collapse, Ng=96 K=6 | Register `NEGATIVE_DEGENERACY_CONTROL`; never primary seed |
| F05 | Search used **L-BFGS-B** not trust-constr | Contract rejects substitution; execute real trust-constr |
| F06 | RE06 was velocity residual LS | Implement \(\nabla K=\nabla H-(DI)^TU-(DJ)^T\Omega\) |
| F07 | S3B “best” B0=0.154 inconclusive | Boundary refine 0.12–0.18; no forced B0 |
| F08 | DYN-B unresolved | Keep UNRESOLVED; primary DYN-A only |
| F09 | G22 used 1e-2 | Restore ring threshold **1e-3**; N48/96/192 ladder |
| F10 | 13 gates, no App07 PDF | Full G00–G44 + supplementary; App07 after freeze |

## Execution graph

```mermaid
flowchart TD
  P0[P0_contract_enforcement] --> A[A_true_thickness]
  P0 --> B[B_direct_grad_K]
  A --> C[C_corrected_S2_S3]
  B --> C
  C --> D[D_trust_constr_and_RE06]
  A --> F[F_baseline_DYN_A]
  B --> F
  D --> E[E_acceptance]
  F --> R[Report_App07]
  E --> R
  B --> G[G_Framework_DD32]
  A --> H[H_A080_Euler_pilot]
```

P0 blocks production RE until negative contract tests pass. F/G/H do not require trefoil RE success.

## P0 — Contract first

Machine-readable [`experiment_manifest.json`](c:/workspace/projects/SST-Workbench/04_tools/A_geometry/4_A002_ridgerunner/Outputs_Ruban/Ruban_R0154_Research_v0.4.2/manifests/experiment_manifest.json) with required solver=`trust-constr`, equality/inequality sets, frozen \(\Gamma,\delta,I_*\), Ng/Nq/Ne, budgets.

Preflight + postflight auditors fail on silent substitution.

**Negative controls C00 (must reject):** L-BFGS for trust-constr; missing Thi/impulse; delta change; wrong parent hash; K wrong; missing geometry; missing exit status; threshold 1e-3→1e-2; CPU-as-GPU.

## A — True thickness

Vendor from v034 (read-only source):

- [`native/octrope_thickness.exe`](c:/workspace/projects/SST-Workbench/04_tools/A_geometry/4_A002_ridgerunner/ruban_research_v034/native/octrope_thickness.exe) + `.c` + build provenance
- [`full_thickness.method_b_thickness`](c:/workspace/projects/SST-Workbench/04_tools/A_geometry/4_A002_ridgerunner/ruban_research_v034/full_thickness.py): \(\mathrm{Thi}_p=\min(\mathrm{MinRad},\mathrm{DCSD}/2)\), \(\lambda=1\)
- Independent fractional contact via v030 [`fractional_kkt`](c:/workspace/projects/SST-Workbench/04_tools/A_geometry/4_A002_ridgerunner/ruban_research_v030/fractional_kkt.py) patterns (vendored copy)

Regress R512/T300 historical Thi. Opt constraints: MinRad branches + active contact distances + trust-region refresh + full nonlinear Thi before accept. Separate geometry representation IDs/hashes.

## B — Direct \(\nabla H\) and \(\nabla K\)

Keep edge-integrated BS variation. Add **independent** double-quadrature energy differentiation (no call into production BS variation). Third route: central FD. Reproduce F02 suite. Validate \(DI,DJ\) and assemble \(\nabla K\). Freeze \(g_*=\rho_f|\Gamma|v_*\).

## C — Corrected scans + extended B0 domain

### Dual degeneration (analytical)

- \(B_0\to0\): double-covered circle.
- \(B_0\to1\): three nonlocal strands → origin; \(B_0=1\) triple self-contact at \(t_k=\pi/2+2\pi k/3\) — **singular negative control only**, not embedded trefoil, not RE seed.
- Upper bound: \(\mathrm{Thi}\le R_0\min(B_0,1-B_0)\) (not a substitute for native/independent Thi).

### Matched impulse identity (verify independently)

\[
I_z=2\pi\rho_f\Gamma R_0^2(1+B_0^2/2),\qquad
R_0(B_0)=L_I/\sqrt{2\pi(1+B_0^2/2)}.
\]

With \(\mathrm{Thi}/L_I\ge0.05\): necessary **\(B_0\le0.8536075991\)** for S3B eligibility. Above this: diagnostic controls only, not optimisation seeds.

### B0 grids (preserve low-B0 + feasibility boundary)

- **Low/historical:** 0.01…0.30 (existing) + local refine 0.120–0.180.
- **Extended:** 0.35, 0.40, …, 0.80, 0.825…0.995 as listed in amendment.
- **B0=1.0:** analytical singular-geometry negative control only.

### Protocols (true Thi only; no vertex proxy)

- **S1:** \(\delta/L=0.05\) over full embedded grid (coarse → promote intervals).
- **S2:** \(\delta=q\,\mathrm{Thi}_{\mathrm{actual}}\), \(q\in\{0.05,0.10,0.20\}\) (different Hamiltonians).
- **S3B:** fixed \(\delta=0.05\,\mathrm{Thi}_{R0154,ref}\), matched \(|I|\), \(q_{\max}=0.10\); verify \(L_I\approx2.52089996\).
- **S3C:** conditional \(\delta=0.10\,\mathrm{Thi}_{ref}\), \(q_{\max}=0.20\).

### Extrema search

Register local min/max, secondary branches, turning points, boundary minima, regularisation sensitivity, rigid-motion generator changes. Independent S1 suggests possible **maximum near B0≈0.85** then decreasing residual — refine whether this survives and whether it is regularisation smoothing. Do **not** infer dynamical bifurcation from residual turning points alone.

### External continuous audit regression (reproduce, do not hardcode)

Selected continuous Ruban points (Γ=2π, \(L_I=2.52089996\), \(\delta=0.007692465\), Nq=8192, Ne=4096, exact tangents): e.g. S1/S3 ε at B0∈{0.130,0.154,0.300,0.500,0.700,0.850,0.900,0.950,0.990,0.995}. Keep continuous vs polygonal separate.

### Diagnostics + outputs

Full domain: actual Thi, analytical bound, MinRad, DCSD, torus minor, nonlocal separation, δ/Thi, ropelength, H, I/J, ε⊥, abs RMS, U/Ω, C3 residual, topology, Ng/Nq/Ne convergence.

New artifacts: `extended_B0_scan.json`, `analytical_thickness_bound_validation.json`, `upper_degeneracy_limit.json`, `extended_regularisation_sensitivity.json`, `B0_extrema_registry.json`, `matched_impulse_analytical_validation.json`, `extended_geometry_convergence.json` + figures spanning B0∈[0,1].

### Budget / priority

Use existing Phase-C **3h** cap: coarse screen first, promote selected intervals. **Must not displace** mandatory constrained RE05 (Branch R) or independent RE06 \(\nabla K\) root solve.

## D/E — Genuine constrained RE

- **Branch R:** best feasible resolved S3B Ruban (not RE05).
- **Branch T:** T300 smooth reconstruction if eligible, else BLOCKED with reason.
- Fourier K=8→16 conditional; Ng evaluation distinct from K.
- Objective \(J_{RE}\); monitor \(\varepsilon_\perp\) + denominator.
- Constraints: \(|I|=|I_*|\), \(\mathrm{Thi}\ge a_{\mathrm{req}}\), momentum compatibility enforced or auto-parametrised + verified.
- **Actual** `scipy.optimize.minimize(..., method="trust-constr", constraints=...)` with validated jac where smooth; nonsmooth Thi via active-set/proxy registered + independent recheck. Adapt jac patterns from v034 [`redistribution.py`](c:/workspace/projects/SST-Workbench/04_tools/A_geometry/4_A002_ridgerunner/ruban_research_v034/redistribution.py) (SLSQP/fractional) into trust-constr `NonlinearConstraint`.
- Full accepted-iteration history (not last-5).
- **RE06:** independent root solve on \(\nabla_q K\) assembled from validated gradients — not velocity residual LS.
- Classification statuses per mandate; FREE RE only if all E1 thresholds incl. ring **1e-3**.

## F — Baseline DYN-A (independent of RE)

Immutable R512 + T300 + RING; matched \(\delta/\mathrm{Thi}=0.05\); \(\Delta\tau\in\{10^{-3},5\times10^{-4},2.5\times10^{-4}\}\); \(\tau_{\max}=0.1\) then conditional \(\tau=1\); SO(3) Kabsch \(\det R=+1\) + SE(3) fixed-generator prediction; per-trajectory \(E_H,E_I,E_J\le10^{-4}\).

## G/H — Conditional

- GPU: Framework AUTOENV + SYCL worker; verify **analytical Rosenhead segment** (not midpoint/LIA); Arc A770 evidence; DD32 tolerances frozen first.
- Euler: A080 periodic pilot only; A076 = filament BS+LIA ≠ 3D Euler; free-space equivalence not claimed.

## Budgets

Primary **14h** (P0 1 + A/B 2 + C 3 + D/E 4 + F 3 + report 1); optional GPU/Euler **+5h**; total cap **19h**. Smoke → pilot → promote.

## Reporting

Full G00–G44 + supplementary gates; App07 `RENDER_ONLY_NO_SCIENCE_PROMOTION` complete PDF after clean-room then evidence freeze; archives `…_v0.4.2_…_outputs/COMPLETE/REPORT_ONLY` + sha256 + report_contract.

## Immediate first steps (after approval)

1. Scaffold v042 + A088-v0.4.2 + freeze ACCEPTANCE + experiment_manifest.
2. Implement P0 auditor + 10 negative contract tests — **block RE until PASS**.
3. Vendor true thickness; RE05 degeneration audit as negative control.
4. Direct energy \(\nabla H\) + \(\nabla K\) validation.
5. Corrected S1/S2/S3 over full B0∈(0,1) (coarse→promote); dual-degeneration + continuous audit regression; then trust-constr Branch R + RE06 (not displaced by extended scan).
6. Baseline F; conditional G/H; App07 + COMPLETE.
