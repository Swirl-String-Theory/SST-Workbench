---
name: Ruban v040 Hydro
overview: "A002 host + A088 falsifier (single canonical impl); H00–H18 / G00–G44 with amended dependency graph (H4 not blocking H5; H6/H7 baseline vs RE); reproduce Protocol B M16 and C M64; COMPLETE clean-room evidence freeze."
todos:
  - id: a088-scaffold
    content: Verify A088 free; A002 ruban_research_v040 + Outputs; A088 FAMILY.yaml refs A002 hashes; experiment_manifest; freeze contracts
    status: in_progress
  - id: h1-kernel
    content: IUT analytical BS + independent v035 reference (no shared imports); unit/scale-covariance tests
    status: pending
  - id: h2-residuals
    content: Reproduce B M16 + C M64 audit; full 16-study B/C matrix; Protocol I freeze; experiment contract audit
    status: pending
  - id: h3-hamiltonian
    content: H3-C/D/F separate; discrete vertex gradient; I/J; FD ladder; fixed delta
    status: pending
  - id: h4-gpu
    content: Independent CPU/GPU records; Arc A770 FP32/mixed/DD32/FP64 separate; no CPU-as-GPU PASS
    status: pending
  - id: h5-re-search
    content: RING controls; B0 scan; momentum-compatible RE; bounded unrestricted Fourier from Ruban+T05 if prereqs met
    status: pending
  - id: h6-h7-dynamics
    content: H6-BASELINE R512/T300/RING; H6-RE if candidate; H7-BASELINE vs H7-RE; SE(3) rigid motion; frozen FT criteria
    status: pending
  - id: h8-h9-report
    content: Probe A076/A080/ETG equations; BLOCKED if no Euler; H9 conditional; App07 after clean-room then archives
    status: pending
isProject: false
---

# Ruban R0154 Research v0.4.0 — Hydrodynamic Selection Principle (amended)

## Frozen placement and identity

- Verify A088 unoccupied on filesystem, FAMILY.yaml, archives, and rebuilt registries (do not trust stale `next_catalog_ids` alone).
- **Runnable host:** A002 `ruban_research_v040/` + `Outputs_Ruban/Ruban_R0154_Research_v0.4.0/`.
- **Falsifier family:** A088 `Ruban_Hydrodynamic_Selection_Principle` — **single canonical implementation** under A002; A088 references A002 version + source hashes; COMPLETE may vendor immutable copy.
- Dependencies: E010 provenance, A004 ETG v0.4.0, Framework v1.1.2. Rebuild via `07_scripts/build_catalog_index.py` and `build_family_hierarchy.py`.
- No Ridgerunner polish; no Canon threshold edits; T05 near-ideal cert not a prerequisite.

## Amended dependency graph

```mermaid
flowchart TD
  H0[H0_freeze] --> H1[H1_kernel]
  H1 --> H2[H2_fixed_edge]
  H2 --> H3[H3_Hamiltonian]
  H3 --> H5[H5_RE_search]
  H1 --> H4[H4_GPU_parity]
  H3 --> H4
  H1 --> H6B[H6_BASELINE]
  H3 --> H6B
  H5 --> H6RE[H6_RE]
  H6B --> H7B[H7_BASELINE]
  H6RE --> H7RE[H7_RE]
  H1 --> H8[H8_Euler]
  H8 --> RingCtrl[H8_ring_controls]
  H2 --> H9[H9_SST_dimensional]
  H5 -.->|not required| H9
  H6B --> H18[H18_decision]
  H7B --> H18
  H4 --> H18
  H8 --> H18
```

- H4 GPU failure must **not** block H5 reference-CPU RE search.
- H6-BASELINE: R512, T300, RING (needs kernel+integrator only).
- H6-RE: only if eligible RE candidate.
- H7-BASELINE: FT perturbation of baselines (no equilibrium-spectrum cert).
- H7-RE: linearised stability of resolved RE only.
- H8 independent of trefoil RE discovery.
- H9 not blocked solely by H5 failure.

## Mandatory audit reproduction (first science)

Gamma = 2π normalised; fixed-edge interior; projected ε_⊥ (not total RMS). Freeze historical regression tolerance before run.

| Protocol | Setting | Target |
|---|---|---|
| B M16 | δ/L=0.05 | R512 ε≈0.083548106; T300 ε≈0.196949924; R≈2.357324 |
| C M64 | δ/Thi=0.05 | R512 ε≈0.085223509; T300 ε≈0.302324321; R≈3.547429; abs RMS ≈0.12432806 / 0.73076853 |

v035 independent reference modules must not import new IUT kernel/fit.

## Complete 16-study matrix

R512×T300 × Protocol B/C × η∈{0.025,0.05,0.10,0.20}; full M-ladder; ε_⊥, abs RMS, dimensionless abs RMS, max residual, total RMS, rank/SVs, U/Ω; geometry hash invariant under Ne/Nq; two successive refinements where feasible; Protocol I scale+δ frozen separately.

## Hamiltonian (H3-C / H3-D / H3-F)

Continuous identity ≠ discrete energy gradient ≠ discrete flow consistency. Discrete vertex gradient via periodic PL basis B_i; FD on actual H_δ,h; fixed δ per trajectory; small energy drift ≠ symplecticity.

## RE search

K=H_δ−U·I−Ω·J; momentum compatibility; consistent origin; B0 scan; if prereqs met ≥1 unrestricted Fourier search from analytic Ruban and from T05; C3-only candidates not unrestricted RE; retain experiment IDs if blocked.

## Dynamics / stability criteria (frozen proposals)

RE residual ≤1e-3; dimensionless abs normal RMS ≤1e-3; E_H,E_I,E_J drift ≤1e-4; unperturbed shape ≤1e-3 at τ=1 and ≤1e-2 at τ=10; G_max≤10 over registered FT window. SE(3) screw motion for predicted rigid trajectory. Report best-fit co-moving + fixed-generator error.

## GPU / Euler / completeness

Separate FP32 / mixed / DD32 / native FP64 records; actual device evidence. Probe A076/A080/ETG equations before claiming Euler. Mandatory `experiment_manifest.json` pre/post audit. Budgets 2+2+2+4+6+4+6=26h caps. Clean-room order: measurements → portable clean-room → gates/decision → freeze hashes → App07 → archives → unpack verify.

## Forbidden claims

No global optimality, Electron Closure, fake full-Euler, GPU from availability alone, etc.
