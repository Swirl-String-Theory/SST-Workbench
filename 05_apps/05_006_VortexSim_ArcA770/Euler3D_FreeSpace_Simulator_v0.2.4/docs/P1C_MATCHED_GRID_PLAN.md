# P1C follow-up: matched-grid campaign (separate tranche, NOT EXECUTED)

This is **not part of v0.2.1 physical validation**. It is the planned next tranche after the source-pinned adapter is verified on Windows.

- Levels: N=48,64,80,96; hold physical box and kernel definition fixed across N, so h=L/N.
- Fix physical final time T and resolve dt by both CFL and explicit temporal study; compare at matched T, never fixed step count with varying T.
- Fix geometric Ruban B0=77/500 independently of physical core a_core and smoothing sigma.
- For each N require a_core/h and sigma/h sufficient for the chosen spectral representation, separately record the Ruban minor radius/h and 2/3 de-aliasing effective support. With the observed 0.7392 cells at N=48 and the *same* box and geometry, N=96 yields only about 1.4784 raw cells; the proposed ladder alone **cannot** achieve a well-resolved core. First vary the physical core/box parameters or increase N, then preregister criteria.
- CPU (FP64) and Intel Arc (FP32) should each save matched full 3D velocity u(t,x), vorticity omega(t,x), and optional vector potential A snapshots (initial, intermediate, final). Save axes, units, normalization, cell-centered vs grid-node layout, FFT convention, field precision, hashes, and source/seed provenance.
- Compare L2 relative and Linf absolute errors for u and omega at the same physical coordinates and timestamps, after specifying conservative interpolation if needed. Report velocity/vorticity divergence, energy, helicity, enstrophy, circulation and a core-profile reconstruction error.
- Distinguish periodic A075 Euler provider comparison (technical parity) from Free-Space operator comparison (different boundary conditions); do not treat the two as the same physical boundary-value problem.
- Target statuses: `NOT_EXECUTED` until actual independent backend runs exist; `UNRESOLVED` while grid/core/box/time convergence is not closed.
