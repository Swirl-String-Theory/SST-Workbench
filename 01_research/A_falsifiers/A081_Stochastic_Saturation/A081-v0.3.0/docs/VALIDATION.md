# A081-v0.3.0 validation and stop criteria

**No previous v0.2.x result may be promoted to a fresh v0.3.0 Euler result.**

## The distinct validation lanes

- **Lane 1:** A075-v0.2.9 `experiment.euler3d.Euler3D`: actual `float64/complex128` 3D ideal-Euler Fourier-Galerkin/RK4 evolution, initialized with the SHA-pinned Ruban trefoil.
- **Lane 2:** a newly implemented PyTorch `float32/complex64` spectral solver on a *verified* Intel Arc XPU or NVIDIA CUDA device. Real FFT, vorticity and RK4 operations run on that device; no CPU fallback.
- **Euler Trajectory Generator v0.4.0:** independently executed for the first *isolated* case as a pinned historical trajectory baseline, not reused as a material-core solver. Framework v1.1.2's 163-file source verification is applied through its pinned bootstrap. The full Framework certification suite is still not executed.

The two full-Euler lanes **share** the A075-generated initial Fourier field and pinned seed. This makes the evolution parity test meaningful but **is not an independent initial-field deposition parity test**. A separate deposition comparison remains a future gate.

## G0–G9

| Gate | Pass condition or evidence status | Fail-closed limitation |
|---|---|---|
| G0 | Exact hash pins on Generator v0.4.0, A075 v0.2.9; Framework v1.1.2 verified; Ruban seed manifest | Any changed external source blocks |
| G1 | Python full-Euler solver executes and writes verified time series/field modes | No old marker run counts |
| G2 | Intel Arc/CUDA full-Euler RK4 executes on device | Availability probe alone never PASS |
| G3 | Relative material-loop Q **and** final low-Fourier-mode errors <=2.5% at fixed N, L, sigma, dt | Similar Q without vorticity field parity insufficient |
| G4 | Energy drift <=2%, helicity drift <=3%, CFL <0.3 | Numerical diagnostics only |
| G5 | 4 effective **2/3-retained** cells across both Gaussian sigma and Ruban minor radius, 3+ spatial levels, 3 time levels, recorded core-family and box variation | Single resolved grid not convergence; profile and box checks are sensitivity until independently certified |
| G6 | >=3 separated minima in nonlocal inter-loop distance below 3 sigma, confirmed per backend | Not collisions/reconnections; none may be invented |
| G7 | Actual Euler vorticity update and separate Cauchy-stretch probe residual <15% and divergence RMS <5e-4 | Material curve != certified vortex centerline; independent tube flux and topology verification remain open |
| G8 | Official Framework certification, with separate qualification evidence | Source freeze != certification |
| G9 | Model comparisons plus plateau and repeated-event evidence on a core-resolved, converged, material system | An excellent curve-fit alone cannot certify a saturation mechanism |

Each run records all gates independently. `SCREEN_PASS` never means production certification.

## Resolution

For Gaussian width `sigma`, Ruban small torus radius `b=0.154`, box length L and N grid cells per axis:

    effective_sigma_cells = (2/3) * sigma * N/L
    effective_ruban_minor_cells = (2/3) * 0.154 * N/L

The planned qualification ladder N=256, 288, 320 with L=4 and sigma=0.10 has effective Gaussian resolution 4.27, 4.80, 5.33. But the **regularization width must remain distinct from Ruban's delta=0.05 and xi**. The finite-core profile is a different PDE initial condition.

The `bi_gaussian` profile uses Fourier kernel 0.7 exp[-(sigma*k)^2/2]+0.3 exp[-(1.5*sigma*k)^2/2], not a rescaled copy of Ruban's filament regulator. Changes in profile family, sigma and box are recorded as sensitivities, not asserted to be physically equivalent.

## Minimum execution order

1. `--plan` and pinned `--preflight` (no solver).
2. `smoke`: isolated trefoil on N32; permits underresolution but **not** physical PASS.
3. `pilot`: isolated N64/96 and paired ring N96; no high-cost qualification.
4. `qualification`: N256/288/320, three dt values, sigma 0.09/0.10/0.11, two kernel families, L4 versus L5 at fixed dx. Requires `CONFIRM` and may exceed available Arc memory/time.
5. `interaction`: N256, full feedback, two closed material loops, T=1.0, dt=0.002; requires `CONFIRM`; stop without events if actual Euler dynamics shows none.

### Critical falsification policy

Q(t)=[L_material(t)-L_material(0)]/L_material(0) is **dimensionless geometry**. Never treat it as triboelectric charge or an invariant circulation. Candidate

    Q(t) = Q_sat [1-exp(-(t-t0)/tau)]

is fitted with t0=0 in the exploratory model comparison; linear and quadratic holdout competitors are mandatory. `tau>0` and adequate observed time versus tau are necessary but not sufficient. No detection of a plateau, no repeated events, or failure of core convergence => G9 `NOT_EVALUABLE`.
