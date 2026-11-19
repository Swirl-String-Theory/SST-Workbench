# Kelvin v0.2.0 qualification ceiling (technical audit)

- Framework v1.1.2 is CANONICAL_FROZEN by external attestation `SST-FRAMEWORK-CANONICAL-FREEZE-2`; 163 source hashes are verified locally only by invoking the unmodified Euler generator `framework_bootstrap.resolve_framework_root()`.
- The freeze attestation itself notes that Windows receipts were not uploaded and scientific Euler physics was NOT_EVALUATED. `CANONICAL_FROZEN` is not a new Kelvin instance FREEZE.
- In ETRG v0.4.0 GPU Euler, `TorchField.fft` calls `torch.fft.fftn` on complex64; `TorchField.rhs` uses FP32. `_ds_add` only compensates tracer positions. Advertised DD32 is not GPU Euler DD32.
- In A075, `experiment/ruban.py` selects original data via `PRIMARY`; source pins are taken from v0.4.0 `resolver/adapters.py`. No rewritten source and no silent substitute are accepted.
- K02 now uses correct A075 grid origin `-L/2+dx/2` rather than `-L/2`, fixing a half-grid-cell phase error in the old generic core extractor.
- K01 measures spatial Fourier high-mode content in the whole box, not intrinsic localized Kelvin wavepackets. It cannot falsify Kelvin energy cascades without repeated encounters and a converged physical decomposition.
- K03 requires a true force via Euler pressure/impulse/energy-momentum transfer; cross-energy derivative is only a surrogate. No force law is inserted.
- The canonical core velocity `1.09384563e6 m/s`, `r_c=1.40897017e-15m` and `rho_f=7.0e-7kg/m3` are not substituted for solver-unit quantities without a separate scaling derivation.
- The analytic Ruban torus minor radius `0.154` is not the 3D Euler Gaussian core width, nor Ruban's `delta=0.05` or `xi/R0=0.017437...`.
- app_07 v0.2.0 validates and renders a report-only contract; it does not perform scientific checks, numerical evolution, framework freeze or certification.
