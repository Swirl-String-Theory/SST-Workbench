# A081 changelog

## v0.2.1 — numerical qualification workflow and source audit

1. Source-pinned generator v0.4.0, framework v1.1.2, Ruban A075-v0.2.9 seed retained without modifying source hashes. Legacy CPU output folder `EulerTrajectoryResolutionGenerator_v0.2.0-outputs` is explicitly treated as a historical in-module label, not a separate generator source.
2. `smoke`, `convergence`, and `qualification` suites with independent CPU/Arc-or-CUDA evolution per scenario. Device availability is probed **before** expensive Python work, but does not count as validation.
3. Three-level time and space comparisons at common matched times; separate Gaussian core and periodic box parameter sensitivity; nominal and 2/3-retained spatial sampling diagnostics. Fixed `T` within each suite.
4. Strict output hash verification, reference/GPU provenance, no silent CPU fallback, independent PASS/BLOCKED recording per backend, immutable run folders, versioned PDF reports, and output ZIP plus SHA-256.
5. Profile-based optional costly runs protected by `--confirm-cost`. Single scenario runs are engineering-only and cannot close convergence.
6. Saturation analysis remains a model-comparison screen. No material-vorticity proof or official framework qualification asserted.

## Issues carried forward

- G7 material vorticity-transport and G8 official framework certification are **not implemented**.
- Spectral FP32/complex64 and DD32 tracer correction are not native FP64 Euler.
- 3D high-resolution qualification may exceed workstation memory.
- No proof that stochastic triboelectric charging transfers to smooth inviscid Euler.
- The initial Ruban dataset is an *analytic reconstruction* with unreplicated author perturbations, not an experimentally stable solution.

## v0.2.0 prior runs: historical context, not re-executed here

- Intel Arc A770 and Python both executed and matched at `N=32`, `T=0.02`, 11 time samples.
- A prior CUDA attempt terminated with `CUDA_UNAVAILABLE`; no successful CUDA numerical execution.
- N=32 core sampling inadequate. The saturation hypothesis remained UNRESOLVED.
