# v0.2.0 pre-registered SST7 / Ruban + Leapfrog study protocol

## Research question and hypotheses

Two independent claims are isolated.

**H-L (material leapfrog):** In a 3D incompressible inviscid Euler field, two closed same-sign coaxial unknot tubes can undergo at least two repeated, resolved exchanges of both axial order and radial extent while retaining distinguishable material vorticity structures, and while the solver converges independently in resolution, time, core width and box size.

- H0-L: no qualified repeated material-core leapfrogging occurs in the tested regime.
- H1-L: a statistically/perturbatively robust repeated material-core leapfrogging solution is found.
- The opposite-sign and far-separation pairs are **directionality/null controls**. Angular/axial order exchange of passive tracers is not material-core persistence.

**H-T (background stabilization):** A Ruban T(2,3) seed immersed in one or two independently moving, fully reciprocal ring/unknot tubes exhibits lower matched-perturbation growth than the isolated Ruban trefoil at the same physically dimensionless endpoint, without relying on remeshing, implicit damping or unresolved core overlap.

- H0-T: no robust and converged reduction in perturbation growth exists in the tested parameter regime.
- H1-T: a stable/relative-equilibrium window is detected, with the effect insensitive to refinement and distinguishable from a frame-translation or a purely numerical stabilization.
- Required controls: isolated trefoil; 1 ring; 2 rings; reversed circulation; optional far-field control.

This falsifier does not assume a particular Swirl Clock law, light speed law, emergent metric, pressure-only gravity mechanism, or material link from phase fibers.

## Equation source and physical-status separation

The reference fluid equation is

\[
 \partial_t\mathbf u+(\mathbf u\cdot\nabla)\mathbf u
 =-\nabla(p/\rho_{\!f}),\qquad\nabla\cdot\mathbf u=0.
\]

The initial smoothed tube field is a new modeled initial condition:

\[
 \boldsymbol\omega_0(\mathbf x)
 =\sum_{j=1}^M\Gamma_j\oint_{C_j}
 \frac{\exp[-|\mathbf x-\mathbf X_j|^2/(2\sigma_j^2)]}
 {(2\pi\sigma_j^2)^{3/2}}\,d\mathbf X_j,
 \qquad [\boldsymbol\omega]={\rm s^{-1}}.
\]

In the periodic box, with the mean zero mode removed,

\[
 \widehat{\mathbf u}(\mathbf k)
 =\frac{i\mathbf k\times\widehat{\boldsymbol\omega}(\mathbf k)}{|\mathbf k|^2},
 \quad\mathbf k\ne0.
\]

The initial Gaussian tube is deposited into the **actual A075 Euler3D** solver and its **actual ETG v0.4.0 TorchField** device code, with no changes to those source files. `sigma` is a finite-core *model* input, **not** Ruban's filament regularizer delta. The strength of the initially constructed tube is not itself evidence of subsequent material persistence.

The filament pathway uses a different model:

\[
 \dot{\mathbf X}_i=\sum_j\frac{\Gamma_j}{4\pi}
 \oint_{C_j}\frac{d\mathbf X_j\times(\mathbf X_i-\mathbf X_j)}
 {(|\mathbf X_i-\mathbf X_j|^2+\delta_j^2)^{3/2}}
 +\mathbf v_i^{\rm LIA}.
\]

LIA (local induction approximation) is applied only to the Ruban candidate; it is a distinct, explicitly weak-provenance comparison, not a substitute for 3D finite-core Euler. No reconnection, dissipation, forced confinement or remeshing is implemented.

Pressure and strain ledger:

\[
 \nabla^2(p/\rho_{\!f})=\frac12|\boldsymbol\omega|^2-S_{ij}S_{ij}.
\]

The generated periodic pressure satisfies the **constructed Poisson equation** by design and therefore is an engineering identity diagnostic, **not** an independent verification of SST gravity or of a physical core pressure measured externally.

## Hard gates and stop criteria

| Gate | Computation | Required before physical certification |
|---|---|---|
| P0 | pin A075 + ETG 0.4.0 + Framework 1.1.2 163-file freeze | exact source hashes and verified runtime before execution |
| P1 | Ruban and ring provenance, units, topology | matching initial data on both engines; no source-target leakage |
| P2 | two actual solvers (CPU FP64, Arc XPU FP32) | both executed, device proof, same time steps and initial fields |
| P3 | resolved Euler core, pressure and vorticity field | retained core width ≥4 cells; divergence and energy drift bounds |
| P4 | spatial convergence at fixed final time | ≥3 grids, matched physical geometry and independent error estimate |
| P5 | temporal convergence at fixed final time | dt, dt/2 and dt/4, with CFL and conservation ledgers |
| P6 | core and domain convergence | independent sigma and box ladders; no fitted stabilization |
| P7 | material-tube identity | labeled 3D vorticity tubes, circulation, no unsupported reconnection |
| P8 | genuine leapfrog | ≥4 axial order reversals, ≥2 radial reversals, repeated material tracking |
| P9 | trefoil stability | perturbation growth conditioned on the same control/end time; robust to amplitude/random modes |
| P10 | pressure / phase / metric attribution | source-resolved pressure + probe principal symbol; no phase-fiber identity assumption |

Numerical STOP if NaN/Inf, CFL beyond configured bound, exhausted memory, hardware mismatch, missing source hash, or unresolved material-core radius. A gate is `NOT_EXECUTED` unless its actual corresponding data exist; engineered identity checks are never promoted to physical success.

### Three separate levels of conclusion

1. **TECHNICAL PASS**: source ingestion, runtime execution, tests, blind integrity.
2. **NUMERICAL SCREEN**: observed filament or low-grid Euler behavior, no stability conclusion.
3. **PHYSICAL QUALIFICATION**: independently matched CPU/GPU fields, full convergence ladder, material topology, controls, and predictive robustness.

As delivered, only (1) and the model component of (2) were executed on the provided container. (3) is not yet tested.

## Independent validation and numerical precision

- CPU reference: ETG `resolver.run` / `resolver.adapters.Adapter`, genuine source-locked A075 `Euler3D` using float64 NumPy/SciPy FFT.
- GPU path: ETG `resolver.gpu_core.TorchField`, device `torch.xpu` on Intel Arc, full-grid FP32/complex64 spectral Euler. There is **no** fallback to torch CPU. CUDA native FP64 is supported by a separate Framework backend, but **not** claimed for ETG v0.4.0 spectral Euler.
- Core and numerical precision are confounded at small grids; report `sigma/dx` and `(2/3) sigma/dx` separately. At n=48,L=10,sigma=.42 these are 2.016 and 1.344 cells: a numerical screening setting only.
- The evolution stepper is RK4 (fourth-order Runge--Kutta) in both paths. A material tube cannot be identified by a passive tracer contour automatically.

## Data restrictions and blindness

The case-label-blind CSV/NPZ results are sealed by a SHA-256 freeze before reveal. The reveal mapping and keyed salt are absent from `*_BLIND.zip`. The geometry is visibly recoverable from coordinates, so this is not double-blind. A public `.field.npz` is not proof of a full Euler validation unless its source and time history are authenticated.

## Falsifier interpretation

A demonstrated transitory `leapfrogging` of markers or a stationary-looking Ruban projected curve cannot establish an eigenmode, Swirl Clock, attractive force or stable particle. Evidence against a candidate is conditional on tested initial-state family and resolved core; failure to find a long-lived state is not a proof that no such state exists.
