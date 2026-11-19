# Technical derivation and provenance: Ruban clock-mode hypothesis

## Governing equation

Incompressible unforced Euler on periodic T^3 (box length L):

\[
\partial_t u + u\cdot\nabla u = -\nabla p / \rho_f, \qquad \nabla\cdot u=0.
\]

Use rotational formulation (correct after Leray projection):

\[
\partial_t u = {\cal P}(u\times\omega), \qquad \omega=\nabla\times u.
\]

Numerical Fourier-Leray projection:

\[
\hat{\cal P}(k)=I-kk^T/|k|^2,\quad k\ne0,\qquad
\hat u(k)={i k\times \hat\omega(k)\over |k|^2}.
\]

The last relation only recovers zero-mean u from a solenoidal omega; any uniform-flow mode must be added separately.

## Exact geometric seed

\[
X(t)=((R+B\sin 3t)\cos 2t,(R+B\sin 3t)\sin 2t,B\cos 3t),
\quad R=1, B=77/500.
\]

This is an analytic Ruban-type T(2,3) centerline, not a certified 3D Euler equilibrium. The Gaussian core is obtained by smoothing the singular line vorticity `Gamma int X'(t) delta(x-X(t)) dt`; after rasterization it is projected to a divergence-free field. The geometric minor radius B, numerical filament cutoff delta, and physical Euler vorticity core width a are three different concepts.

## Full backreaction and tangent linear dynamics

Set `u0(0)=P(BiotSavart[omega_trefoil])+A sin(2pi y/L) e_x`. Shear alone is stationary and solenoidal. Once superposed the entire u0 evolves under Euler; its background is **not held fixed**.

For `u(t)+epsilon v(t)`, the exact linear Euler tangent (rotational form) is

\[
\partial_t v = \mathcal P[v\times (\nabla\times u) + u\times(\nabla\times v)].
\]

This is the derivative of the full Euler right-hand side, not an independently evolving passive tracer. The perturbation initial velocity is a central finite difference of two displaced smooth Ruban centerlines with unchanged Gamma. A finite curve shift is **not certified as an exact volume-preserving material diffeomorphism** until that mapping is constructed and tube topology is tracked; thus mode ID is provisional.

## Why observing an FFT peak is insufficient

If the base is time-dependent, `A(t)` is not an autonomous linear operator and `v(t)` need not be a pure exponential eigenmode. Need either a valid relative equilibrium (including translation and rotation) or a converged periodic base and its Floquet monodromy. Translation-only least-squares residual is diagnostic only; cubic periodic box is not continuously rotation invariant.

The run's `projection(t) = <v(t),v(0)>/<v(0),v(0)>` provides a scalar probe, not a physical eigenfrequency. Even a clean peak in one probe cannot certify a stable knot.

## Same-mode mass / stiffness / gyroscopic tensor

For a fixed divergence-free *material displacement* basis `xi_i(x)` with physical mode amplitudes q_i in meters:

\[
M_{ij}=\rho_f\int_{\mathcal D}\xi_i\cdot\xi_j\,d^3x \quad [kg].
\]

The isovortical variation of background omega is

\[
\delta_i\omega=\nabla\times(\xi_i\times\omega_0),\quad
\delta^2_{ij}\omega={1\over2}\nabla\times(\xi_i\times\delta_j\omega+\xi_j\times\delta_i\omega).
\]

For the kinetic Hamiltonian H = (rho_f / 2) int |u|^2,

\[
K^H_{ij}=\rho_f\int(\delta_i u\cdot\delta_j u + u_0\cdot\delta^2_{ij}u)\,d^3x\quad [N/m].
\]

This is an *unconstrained energy Hessian*, not automatically the effective stiffness in a translating or rotating frame. For a stationary/relative-equilibrium solution the correct second variation is that of the augmented Hamiltonian H - U.P - Omega.J plus the required circulation/topological constraints. Its actual admissible second variation must be computed and checked for gauge-invariance. Until then, G6 is BLOCKED.

A possible antisymmetric isovortical two-form is

\[
G^{candidate}_{ij}=\rho_f\int\omega_0\cdot(\xi_i\times\xi_j)\,d^3x\quad[kg/s].
\]

Its representation as a gyroscopic second-order term depends on the exact reduced phase-space brackets and on possible gauge, frame and constraint contributions. The candidate formula must not be silently promoted to a certified mechanical G.

Only after matching the same intrinsic mode do we test

\[
\det(K - i\omega G - \omega^2 M)=0,
\]

and even this quadratic pencil requires derivation of the second-order reduction from noncanonical Euler dynamics. A first-order Hamiltonian reduced model may be the correct alternative. Numeric extraction of M,G,K from one frequency is structurally nonidentifiable (M,G,K can all be rescaled together).

## Blindness and independent checks

No input uses `alpha`, `hbar`, `m_e`, `c`, or any SST canonical speed. Gamma is an independently selected circulation in simulation units, and rho_f=1 only a harmless uniform density normalization in the governing equation. The code never uses target clock factors in the blind solver. Background amplitude sign and orientation are independently controlled.

A valid comparison must be made after the following gates: exact geometry and material vorticity field; time+space+core+box convergence; stable relative equilibrium or periodic orbit; robust multi-observable frequency; distinct CPU vs actual GPU field evolution; same-mode M/G/K with constrained Hessian; cross-mode universality if a clock claim is made.

## Dimensional checks

`[u]=m/s, [omega]=1/s, [Gamma]=m^2/s, [M]=kg, [G]=kg/s, [K]=kg/s^2, [omega_mode]=1/s`. In the physical rescaling `t*=R0^2/Gamma`; all experiments compare frequencies in fixed nondimensional Gamma/R0² units, with fixed physical final time across resolution ladders.

## Known limits

1. Uniform `U0` adds only Galilean advection. Identity: RHS(u+U0)-RHS(u)= -(U0.grad)u, on the divergence-free function space.
2. No background at A=0 recovers isolated seed, not necessarily a steady state.
3. Reverse sign A->-A tests chirality and odd-in-background shifts; even-in-A effects cannot simply be assumed.
4. A shear is not the same as a dense lattice of parallel material vortex cores: use additional fully coupled seeds after basic gating.
5. Fixed core width smoothing differs from an actual material finite-core profile; repeated core profiles are indispensable.
