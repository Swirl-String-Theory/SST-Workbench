# v0.2.0 vs v0.1.2

- Preserves earlier geometry/centerline linking parser and native C++ in-place without overwriting v0.1.2.
- Adds analytic Ruban T(2,3) `B0=77/500`, exact-coefficient provenance; correctly separates filament delta from Gaussian Euler sigma.
- Adds true two-unknot leapfrog initial geometry, reverse-circulation null, far-separation null, Ruban + one/two unknots, and a winding-reversal control.
- Adds independent deterministic regularized Biot--Savart + optional Ruban local induction simulation with perturbation-pair growth, impulse/length and mesh distortion diagnostics; no artificial remeshing.
- Adds blind 7-case preregistration with opaque case IDs and 2/7 holdout, SHA-256 freeze and fail-closed reveal; separate BLIND/REVEALED output archives.
- Adds mandatory integration with pinned Euler Trajectory Generator v0.4.0 + canonical-frozen Framework v1.1.2, pinned A075 source, optional A077.
- Adds fully reciprocal source-pinned A075 *mixed* 3D Euler initial conditions (Ruban + one/two rings and independent two-ring leapfrog cases); CPU NumPy/FP64 and Intel Arc XPU/FP32 integration via ETG v0.4.0 authentic kernels.
- Adds periodic pressure Poisson enstrophy/strain diagnostic from evolved velocity and toroidal-vorticity peak diagnostics on the physical full grid. These are not material tube identity tracking.
- Adds numerical (not physics) Euler CPU/XPU parity and explicit source/gpu execution evidence, plus independent grid/dt/core/box planning ladder.
- Adds run_all.cmd, run_all_smoke.cmd, run_all_extended.cmd, run_euler_only.cmd and immutable output archiving.
- Records physical status as UNRESOLVED until source-confirmed actual GPU execution, material core identity and multi-axis convergence.

- Complete coupled-control comparison extended to all seven 3-D Euler scenarios (isolated Ruban; one/two rings; circulation reversal; leapfrog pair, opposite and far-separation nulls), for both actual CPU and XPU paths.
- New `sst7_physics.mixed_compare` emits a fail-closed, machine-readable control ledger without asserting physical stabilization or material leapfrogging.
