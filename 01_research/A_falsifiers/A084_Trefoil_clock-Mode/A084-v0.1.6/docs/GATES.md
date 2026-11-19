# v0.1.4 G3 MATERIAL TRACKER FIREWALL

The polygon knot determinant 3 and no sampled nonlocal contact do NOT qualify an actual vortex tube. Required: independently resolved vortex-line/core surface, tangent alignment, local curvature and time-continuous contact controls, independent sample count/resolution. A geometric rigid return is not a periodic Euler flow (rotations are not continuous symmetries of a periodic cube). A `TrueReturnMonitor` candidate is still only a candidate. v0.1.4 G3 never advances beyond UNRESOLVED. G4 remains BLOCKED_G3. Both CPU and native Intel SYCL/DD32 research paths still require full-field and material-tracer parity and qualified convergence.

---

# Pre-registered falsification gates — NO retrospective PASS promotion

## Gate sequencing

G0 (pinned-source provenance) -> G1 (material finite-core geometry + resolution) -> G2 (conservation and convergence) -> G3 (relatively stationary/periodic base) -> G4 (stable intrinsic eigenmode) -> G5 (backreaction isolation and signs) -> G6 (same-mode M/K/G identification) -> G7 (independent GPU parity) -> G8 (full ladders) -> G9 (clock universality, only if G0-8 qualify).

Technical G2 diagnostic may be computed for screening even when scientific gates G0 and G1 fail. Report raw measurements and a 'screen' state only.

## Prediction and null

H0: There is no reproducible isolated stable intrinsic trefoil mode with a nonzero background-dependent angular-frequency shift after extracting material-vorticity motion and removing trivial translation/rotation and sampling/box artifacts; or a candidate mode lacks an identifiable same-mode physical M/K/G explanation.

H1: At least one stable mode persists through the prepared background series, has a nonzero reproducible intrinsic frequency shift exceeding its combined uncertainty (not merely FFT-bin drift), while its same-mode reduced mechanical description predicts both its eigenfrequency and its shift on independently calibrated holdout backgrounds.

Do not accept H1 without all prerequisites. A negative result may be restricted to scanned geometry, core profiles, field strengths, and simulation time. G3 unresolved is not a refutation of all possible trefoil equilibria.

## Numerical entry criteria

- >=4 **effective spectral** grid cells per physical Gaussian core scale a *and* Ruban minor radius B0; strong confirmation >=6, preferably >=8.
- `a < B0` geometrically, but a Gaussian tails outside that radius and is not a hard separated tube. Track actual vorticity tubes/contact and ensure no link is invented by the initial smoothing.
- Energy drift <1e-3, normalized divergence <1e-8 in qualified FP64 runs, helicity drift and spectral tail reported.
- Fixed final absolute simulation time across N and time-step ladders, CFL (Courant–Friedrichs–Lewy) measured, non-dimensional time Gamma t/R0² fixed.
- Spatial N ladder at fixed physical L and a, e.g. 256,320,384 if resource allowed; physical a/L box, a/core, finite profile shape ladders separate.
- Temporal step ladder dt, dt/2, dt/4 at fixed final time; independent one-step convergence of the tangent linear system.
- Perturb amplitudes 0.005, 0.01, 0.02 R0 must show linear-regime agreement; at least 2 shape-modes and 2 independent measurement probes.
- Background A=0, +/-0.025, +/-0.05 and a homogeneous flow null, with a background full-field evolution not a fixed external force.
- Basis/projected mode identity and symplectic frame gauge fixed before M/K/G comparisons; K is constrained H_aug Hessian and is independently computed, never chosen from target frequency.
- All field outputs and integration errors hashed; source manifests include tool chain info, actual device name, actual precision and FFT backend. CPU vs real XPU or CUDA separately run and independently signed.

## No-go / stop conditions

`NO_RELATIVE_EQUILIBRIUM` => do not identify FFT peak with eigenfrequency. `MATERIAL_CORE_NOT_TRACKED` => do not claim vortex knot stability. `MKG_UNIDENTIFIABLE` => do not claim an added-mass time-dilation mechanism. `UNIVERSALITY_FAILED` => may still be background dispersion, but not universal SST clock scaling. `DEVICE_UNAVAILABLE` => GPU `NOT_EXECUTED`, never PASS. `FRAMEWORK_HASH_MISMATCH` => exit before qualification. `FRAMEWORK_HASH_UNAVAILABLE` => exact project source identity unverified; smoke-only.

## Additional external data

Original Euler Trajectory Resolution Generator v0.4.0 source root with 208 manifest entries; original A075 source pinned for experiment/ruban.py and experiment/euler3d.py; Canonical Framework v1.1.2 source freeze record; preferred Ruban primary seed. For absolute portability, copies of original licensed source are **not fabricated** inside this new package.

### v0.1.3 added gate firewall

- `G3=UNRESOLVED`: grid-translation correlation is a numerical diagnostic, never a material Ruban relative equilibrium or Floquet periodic orbit proof.
- `G4=BLOCKED_G3`: matrix-free frozen-Jacobian Ritz calculation is an operator check only; physical G4 requires a qualified steady base or a true time-dependent monodromy over a qualified periodic material orbit.
- `G6=BLOCKED`: no new same-mode constrained M/K/G identification.
- `G7=BLOCKED`: latest v0.1.3 CPU and GPU G3/G4 full-field parity not executed; prior v0.1.2 paired DD32 records are not automatically transferable.
- `G8=BLOCKED`: finite-core resolved reference and independent spatial/time/box/profile ladders not completed.
- The native DD32 source remains pinned and unchanged; its N256 25.31 GiB estimate is a hard preflight BLOCK under 10 GiB budget.
