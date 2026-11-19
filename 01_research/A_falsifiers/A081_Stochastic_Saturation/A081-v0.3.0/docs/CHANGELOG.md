# Changelog

## A081-v0.3.0 — New finite-core research branch

- Keeps v0.2.4's G5 temporal correction as a frozen historical result, without promoting old passive-marker trajectories.
- Uses an exact, SHA-pinned A075 v0.2.9 2048-point Ruban T(2,3) initial centerline, with Gaussian spectral smoothing and a second optional closed vorticity loop.
- CPU lane: reference A075 real 3D Euler evolution; GPU lane: independently implemented device-executed Torch spectral Euler/RK4. The initial field is shared intentionally. No fallback.
- Euler Trajectory Resolution Generator v0.4.0 and Canonical Framework v1.1.2 source pins are checked; generator's isolated passive baseline is executed separately.
- Adds spatial / temporal / sigma / profile-family / box scenarios, explicit high-cost confirmation, immutable ZIP/sha256 outputs, conservative verdicts.
- Adds energy, helicity, incompressibility, Cauchy-probe, profile and encounter diagnostics; adds exploratory exponential/linear/quadratic holdout comparisons.
- Known limitations: periodic domain, unverified material vortex tube geometry, unverified independent initial field deposition, device-specific GPU precision and full Framework qualification not completed.

### Release verification

- Python tests: see `docs/RELEASE_VALIDATION.json`.
- Actual local reference smoke with copied hash-matching A075 source pair and exact seeded geometry: executed; **this is not an official source-pinned Framework+Arc/CUDA certification**.
- No GPU on release host; **GPU validation NOT_EXECUTED**.
