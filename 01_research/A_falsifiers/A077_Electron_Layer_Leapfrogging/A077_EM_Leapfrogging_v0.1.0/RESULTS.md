# Executed exploratory results — 2026-11-14

**Status: exploratory only, not an SST physical validation.** All quantities here are nondimensional numerical-model quantities unless explicitly stated otherwise.

## 1. Geometry test: two periodic helices

Parameters: `L=π`, `R=1`, `a=0.1`, `Γ=1` (illustrative), `N=32` points per helix, periodic images ±2, `dt=0.015`, final time `t=1.5`. In the displaced case the second helix starts with `Δz=L/40` relative to the symmetric case.

| Configuration | Mean radius helix 1 at t=1.5 | Mean radius helix 2 at t=1.5 | Phase difference (rad) |
| --- | ---: | ---: | ---: |
| Symmetric (zero offset) | 1.000000 | 1.000000 | 3.141593 |
| Shifted L/40 | 1.020151 | 0.979385 | 2.963001 |

The disturbed configuration shows a short-time, opposite-signed radial change. **This does not establish a completed leapfrogging exchange, periodicity, stability, or EM radiation.** Visualizations in `outputs/helices_trace.png` show monotonic changes over the short interval.

## 2. Numerical sensitivity scan

Maximum absolute difference from the base case across final mean radii and phase (mixed dimensionless/radian diagnostics, not a consolidated relative error):

| Change | Maximum absolute difference |
| --- | ---: |
| Periodic image layers 2 → 1 | 2.42e-4 |
| Periodic image layers 2 → 3 | 2.92e-5 |
| Number of points 32 → 48 | 4.30e-4 |
| Time step 0.015 → 0.0075 (same end time) | 2.58e-13 |

The short-time filament trajectory is very insensitive to time-step halving at the displayed precision. **Spatial and periodic-image convergence remain unqualified**; this scan includes no error bound for the continuum Euler equation.

## 3. Maxwell local-map tests

Manufactured smooth stationary 2D Euler flow (periodic Taylor–Green vortex), on a 128×128 Fourier grid with `κ=1` for nondimensional demonstration:

- Maximum `|E·B|`: `0` (algebraic identity).
- Net charge `∫∇·E dxdy`: `−5.48×10⁻¹⁶` (roundoff; periodic integral must vanish).
- Local charge-density RMS: `1.41421` (nonzero local charge densities still integrate to zero).
- Steady Faraday residual `max|curl E|`: `3.45×10⁻¹⁴` (roundoff).

Analytic nonidentifications with general Maxwell solutions:

1. `E=-κ v×ω` forces `E·B=0` always; generic Maxwell solutions can have `E·B ≠ 0`.
2. `E/B=|v_perp|`, not automatically `c`.
3. For localized core vorticity, local `E` and `B` are zero outside the core, so no Coulomb or magnetic dipole far field.
4. On decaying/periodic domains the total electric charge derived from local `E` is zero.
5. Euler linearized about an unforced homogeneous rest state has no `ω=c|k|` transverse radiation branch.

**Verdict:** the tested *local* identification fails as a complete theory of electromagnetism. This does not exclude a different nonlocal SST reconstruction or a dynamically structured background with genuinely derived EM degrees of freedom.

## 4. Gate outcomes

- CPU Python: **EXECUTED**; 5 smoke tests passed; preliminary filament experiment executed. **NOT CERTIFIED as full Euler**.
- Intel Arc / NVIDIA CUDA: **NOT RUN**.
- Euler Trajectory Generator v0.4.0: **NOT CONNECTED / NOT RUN**.
- Canonical Framework v1.1.2: **NOT CONNECTED / NOT RUN**.
- Ruban Trefoil seed: **NOT CONNECTED / NOT RUN**.
- Electromagnetism: **FAIL for naive local map; GENERAL SST CLAIM UNRESOLVED**.

## 5. Next certification work

1. Replace finite-filament approximation with independently verified finite-core Euler fields using actual Generator v0.4.0 and Framework v1.1.2 interfaces; preserve exact Ruban seed provenance.
2. Grid and periodic-image/box convergence for short and long trajectories, plus conservation of circulation, helicity, impulse and energy with recorded tolerances.
3. Identify complete recurrent leapfrogging cycles with fitted period and bounded return-map error, not just an initial exchange.
4. Independently implement and **execute** Intel Arc/CUDA lane and compare matched observables; missing execution remains NOT RUN.
5. Specify and test a truly nonlocal EM reconstruction: independent Gauss and Ampère–Maxwell closures, net charge, orientation-independent transverse `c`, far-field, and energy flux. Keep `c`, `e`, `μ0`, `ε0` out of candidate fitting unless independently fixed by SST evidence.
6. Only then extend to canonical Ruban Trefoil seeds and knot topology tracking (linking/writhe/twist framing, reconnection detectors).

## Note on supersonic terminology

The fluid used in this benchmark is incompressible. Its sound speed is formally unbounded in the Euler incompressible idealization, so the usual compressible Mach criterion is not defined. No claim of supersonic propagation is made.
