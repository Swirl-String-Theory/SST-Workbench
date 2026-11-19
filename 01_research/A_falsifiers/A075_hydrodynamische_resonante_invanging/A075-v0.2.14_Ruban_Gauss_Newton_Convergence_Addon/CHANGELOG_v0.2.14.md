# A075-v0.2.14 — Gauss--Legendre direct Newton--Krylov on three resolved levels

- Retains immutable A007/A075-v0.2.9/v0.2.12/v0.2.13 source and outcome references.
- New GL4 field entered directly into *every* Newton and residual evaluation, with GL6 direct off-grid trigonometric interpolation as independent quadrature holdout.
- FFT-shift GL4 implementation matches prior independent GL4 matrix evaluation to near machine rounding; check in tests.
- Analytic directional derivative for the complete normal-graph, speed weighted and two-phase gauge constrained nonlinear residual; compares against centered finite difference.
- Test of scalar versus normal-plane rotation Krylov preconditioning, where preconditioning does not alter original equation.
- Three independent optimization attempts on N=1280,1536,2048 with conservative max segment / delta <= 0.25.
- Individual output archives with SHA-256, scientific gate ledger, iteration history, geometry NPZ, CSV and plotted PDF report.
- No spectrum has been run: residual threshold 1e-8 and successful Newton termination both remain unachieved. All three tested runs ended at MAX_NEWTON after two iterations.
- Not official Framework 1.1 runtime certification; scientific TeX report adopts its section structure and includes plots from real measured CSV.
