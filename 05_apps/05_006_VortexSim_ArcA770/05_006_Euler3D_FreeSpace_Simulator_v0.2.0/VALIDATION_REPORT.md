# Validation report — Euler 3D Free-Space Simulator v0.2.0

Date: 2026-11-07. Status: **DEVELOPMENT / NOT CERTIFIED**.

## Executed locally

- Reference environment: Linux / Python 3.13 / NumPy 2.3.5 / SciPy 1.17.0; 13/13 automated tests PASS.
- AS01 analytic Torus T(p,q) curvature expansion: numerical check of O((b/R)^4) remainder PASS locally (not production-certified).
- AS04 static free-space Gaussian-line self/mutual energy with 1024 midpoint segments per component, sigma = 0.012, 0.020, 0.040, gaussian and matched-moment mixture. Both profiles *genuinely integrated*.
- Four-accounting-term identity: E_BB + E_KB + E_log + E_finite equals E_KK + E_BB + E_KB by construction, not evidence of four independent physics sectors.
- G2 ring-axis screening: ideal zero-core ring target Gamma/(2R) = 0.500000000 m/s, discrete finite-core grid numerical u_z = 0.493845336 m/s, relative difference = 1.2309%. Since sigma=0.3 and dx=0.125, finite-core/model error remains and convergence is not certified.
- Unforced free-space rotational-form Euler smoke tests: n=24 ring and Ruban, dt <=0.003, t_end=0.006; smooth initial line vorticity is reconstructed as discrete curl-of-curl. Both runs expose excessive initial change (approximately 12–13%) and a non-negligible boundary shell. Small short-time energy drift must NOT be taken as Euler accuracy.
- Independent Python FP64 reference: EXECUTED. PyTorch CPU FP64 numerical parity test: EXECUTED. Intel Arc XPU: **NOT_EXECUTED**, dual execution: **BLOCKED_DUAL_EXECUTION**.
- Official local ETG v0.4.0 + Framework v1.1.2 provider source-attestation: **NOT_EXECUTED locally** (provider code is not installed in this container). Preflight refuses CERTIFY.

## Static ratio at fixed shape and sigma=0.020

| Core profile | E[T(3,6)] / E[T(2,3)] | Renormalized per-length difference D |
|---|---:|---:|
| gaussian | 2.242882316 | 3.351239578 |
| mixture | 2.234214427 | 3.359796372 |

The two profiles have the **same second-moment width** but differ in the vorticity distribution. Profile independence is **not established**. The requested AS02 sigma -> 0 convergence and AS03 noncommuting core-coalescence limit remain unresolved/not executed.

## Four-term numerical accounting (demonstration at sigma=0.2, reference R0=1.0)

| Term | Energy (normalized SI illustrative scale, J) |
|---|---:|
| E_BB | 0.649763557 |
| E_KB | 0.405665496 |
| E_log | 1.652253528 |
| E_finite | 0.729830675 |
| Total | 3.437513256 |

Each term's value depends on the chosen background, finite-core profile, reference scale and circulation. E_finite may be negative for other choices. No fourth independent energy was added to the Euler Hamiltonian.

## Scientific gates

| Gate | Status | Next qualification |
|---|---|---|
| P0 | BLOCKED | Execute official ETG v0.4.0 `verify_source.py` and Framework v1.1.2 `framework_preflight.py`, then bind verified provider API |
| AS01 | LOCAL_NUMERICAL_EVIDENCE | Extend independent analytic geometry/embedding families |
| AS02 | UNRESOLVED | Fixed geometry, independently resolved decreasing sigma and extrapolated length/log coefficient |
| AS03 | NOT_EXECUTED | Prescribed b/sigma hierarchy; distinguish physical separated vs overlapping cores |
| AS04 | UNRESOLVED | Profile-independent renormalized geometry residual, distinct embeddings and holdouts |
| AS05 | NOT_EXECUTED | LIA vs finite-core Euler at fixed physical time with topology/transport diagnostics |
| AS06 | BLOCKED_DUAL_EXECUTION | Actual Intel Arc A770 XPU or NVIDIA CUDA on supported Windows hardware, plus FP64 reference |
| G0 finite-core | UNRESOLVED | Reduce solenoidal reconstruction distortion and core overlap |
| G1 free-space | SCREENING_ONLY | Domain truncation/zero-padding, independent direct Biot–Savart, field convergence |
| G2 ring | SCREENING_ONLY | Finite-core ring asymptotics, fixed initial conditions, space/time convergence |

## Source provenance

- `docs/CANON_SECTOR_EXCERPT.md` maps the actual uploaded Canon v0.8.36 and research-track contributions without promoting speculative effective terms to exact Euler Hamiltonian.
- `docs/SOURCE_CANON_SHA256.txt` contains authoritative hashes of user-supplied Canon, research-track, nonrelease speculative file, and earlier Euler v0.1.0 ZIP.
- Every run carries `provenance.json` with the Ruban seed SHA-256 and local framework preflight state.

No gravitational, Compton, electron or proton mass claim is certified by this software.
