# Kelvin Carrier Coherence & Universality — methodology

**Status:** Development-only source package. No new completed Euler experiment.

## Scientific hypotheses and disproof boundaries

- **K01 / Cascade:** Closed vortex carriers can withstand repeated
  encounters without progressive conversion of coherent energy to
  increasingly fine internal modes. Observe spatial spectral fraction
  `eta_UV = E(|k|>kstar)/E(k !=0)` with a physical fixed `kstar`. This
  **field-wide** observable can reveal a numerical cascade, but is not alone
  a decomposition into an intrinsic knot mode. Require localized mode
  projectors, comparative isolated/no-encounter controls, a material tube,
  energy balance, invariant budgets, at least 10 independently registered
  encounters, convergence in three spatial resolutions, box/width/time
  ladders and two independently executed Euler providers before assessing
  persistent coherence loss. Numerical aliasing can also populate high k.

- **K02 / Core:** For a locally straight Rankine vortex, inner and outer
  azimuthal velocities meet at `a_core`: `Gamma/(2pi a_core)`. For a smooth
  Gaussian vortex, `Gamma_enc(a_core) = Gamma_total(1-e^-1)` if the Gaussian
  radial scale is defined by `exp(-(r/a_core)^2)`. No sharp material boundary
  exists for the Gaussian. For a curved trefoil, compare independently
  extrapolated tangential velocities across candidate core surfaces and
  test vorticity distribution, cross-section anisotropy, pressure normal
  compatibility and perturbative stability separately. Continuity alone is
  neither necessary evidence of a stable knot nor a proof of Euler dynamics.

- **K03 / Orientation:** A candidate universal Newtonian monopole would
  need a statistically resolved nonzero orientation-averaged radial force,
  force exponent approaching 2 and orientation dispersion approaching zero
  for growing separation relative to genuine core size. A vortex-ring
  far-field velocity is dipole-like; it need not generate a monopole force.
  The package's finite-core filament cross-energy-gradient is only a
  **proxy/control**, not a pressure-derived force on a material vortex.
  The physical test must use independently derived material momentum flux or
  validated carrier impulse evolution, matched orientations and actual
  free-space domain convergence. If the mean is unresolved, epsilon_orient
  is undefined, not PASS or FAIL.

## Canonical dimensions and non-circularity

- `Gamma_0 = 2*pi*r_c*v_swirl` has units m2/s and evaluates to
  9.683619203488876e-9 m2/s. This is a *definition* of a characteristic
  scale, not independent validation of a resolved circulation.
- `rho_f = 7e-7 kg/m3`. The control calculations intentionally use
  dimensionless `rho_model=1`, `Gamma_model=2*pi`; not SI forces or atoms.
- `R=1`, `rminor=77/500=0.154` describes Ruban carrier geometry;
  **`a_core` must be independently obtained.**
- Swirl clock and gravitational laws are OUT OF SCOPE for this pilot.

## Validation ladder

G0 catalog ID conflict check (external); G1 freeze external source hashes;
G2 verified Ruban seed and core; G3 reference Python/C++ *actual Euler*;
G4 Arc/CUDA *actual Euler*; G5 matched-time cross-provider parity;
G6 grid/time/core/box convergence; K01, K02, K03 scientific gates;
G10 independent topology/invariants; G11 blind commit/reveal;
G12 report PDF/ZIP/hash provenance and official certification.

Each gate must independently report PASS / FAIL / BLOCKED / UNRESOLVED.
No synthetic control may satisfy the two-lane scientific execution contract.

## Unsupported shortcuts

- Python NumPy and the same Python code running via torch CPU are not
  independent scientific implementations.
- Python-generated field + GPU-only passive tracer is not a GPU Euler backend.
- A filament regularization does not become full Euler because it uses
  Biot-Savart.
- A transient frozen-base eigenpair (A064) is not automatically a
  time-harmonic stable eigenmode.
- An inverse-square exponent from a proxy does not imply gravity.
- No choice of `a_core` solely to improve K02 residual.

## Analogy

A water whirlpool can keep its overall loop shape while ripples inside
become ever smaller; the loop's survival alone does not prove that its
original organized motion survived.
