---
name: Ruban v041 Closure
overview: "A088-v0.4.1 under A002 ruban_research_v041 (v040 read-only). Edge gradient + three derivative routes; discrete A_h with cutoff/compatibility diagnostics; S1/S2/S3 with Thi/L_I>=0.05 and q_max; trust-constr + independent RE06 root solve; F/G lane split; Framework DD32; A080 periodic Euler pilot."
todos:
  - id: v041-scaffold
    content: Scaffold ruban_research_v041 from v040 copy; freeze contracts; A088-v0.4.1; catalog rebuild
    status: in_progress
  - id: phase-a
    content: Abs RMS dual-scale; M128; independent QR fit IUT (no reference import)
    status: pending
  - id: phase-b
    content: Three derivative routes; reproduce DH~4.86367917188225; full geometry FD suite
    status: pending
  - id: phase-c
    content: A_h assembly; cutoff/nullspace/compatibility; DYN-A/B/C; DYN-B may stay UNRESOLVED
    status: pending
  - id: phase-d
    content: S1/S2/S3 with L_I, Thi_min=max(0.05*L_I,delta/q_max); Ng/Nq/Ne separate
    status: pending
  - id: phase-e
    content: trust-constr J_RE + RE06 root solve; classify FREE/BOUNDARY; persist geometries
    status: pending
  - id: phase-fg
    content: F-BASELINE-DYN-A / F-DYN-B / F-RE / G-BASELINE / G-RE; SO(3)/SE(3); dtau ladder
    status: pending
  - id: phase-hi-report
    content: Framework DD32 (verify Rosenhead segment); A080 periodic pilot; App07; COMPLETE; clean-room
    status: pending
isProject: false
---

# Ruban v0.4.1 (amended approval)

## Immutable discipline

- v040 sources/outputs/archives are **read-only references**.
- All edits in `ruban_research_v041` + `Outputs_Ruban/Ruban_R0154_Research_v0.4.1`.
- Single canonical A002 impl; A088-v0.4.1 pointer + hashes.

## Amended dependency graph

S1/S2/S3 and GPU and Euler do **not** require DYN-B closure. F-BASELINE-DYN-A and G-BASELINE independent of trefoil RE. Formal G-RE requires validated RE.

## Phase B — three derivative routes

1. Edge-integrated variational identity (direct segment velocity).
2. Independent direct/AD differentiation of discrete H.
3. Independent central FD (not required at machine precision).

Energy quadrature order = convergence study, not a third algorithm. Target DH≈4.86367917188225 vs analytical derivatives. Promote H3-D only after full geometry suite.

## Phase C extras

Singular-value cutoff sensitivity, pseudoinverse sensitivity, near-null velocity amplification, ||Xdot||, normal velocity vs continuous, rank-during-evolution, instantaneous dH/dt dI/dt dJ/dt. Freeze rank tolerances before results. Degenerate null ≠ automatic tangential gauge.

## Phase D — S3 scale

L_I = sqrt(|I_target|/(rho_f|Gamma|)); Thi/L_I >= 0.05; delta/Thi <= q_max in {0.10,0.20}; Thi_min = max(0.05*L_I, delta/q_max). Freeze I_target, delta, thresholds before opt. S2 keeps Ng/Nq/Ne separate; S3 fixed delta.

## Phase E

trust-constr for J_RE ≠ zero of δK ≠ free RE ≠ boundary min. Retain RE06 independent root solve. Report multipliers when constraints active. Persist all useful candidates with full coords.

## H/I

Verify Framework BS worker is analytical Rosenhead segment. A080 = periodic Euler pilot with four-way distinction (backend / init / comparison / free-space / equivalence). Confirm A076 equations from local source (filament BS+LIA).
