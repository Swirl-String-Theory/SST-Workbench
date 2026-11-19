# v1.1.2 RC1 — GPU environment bootstrap + CUDA FP64 provenance

- Base: immutable `v1.1.2_NATIVE_FP64_PREFERRED_DEVELOPMENT.zip`.
- Corrected `CUDA_DD32_BUILD.json` precision field from `dd32-fp32x2` to `multi_mode_binary`; runtime evidence retains exact active `float64` or `dd32-fp32x2`.
- Added provider- and Python-ABI-specific virtualenv bootstrap with already-qualified environments reused read-only.
- Added explicit no-fallback selection and offline `plan`, and isolated generated GPU instance bootstrap.
- EulerTrajectoryResolutionGenerator v0.3.0 is used as source for interpreter selection design, not imported as an Euler solver or as qualified GPU numerical evidence.
- GPU environment creation is a dependency installation only; native compilers/drivers/solvers and A999 G10 require separate hardware testing.
- This release is **RC1 / not CANONICAL_FROZEN** until same-bytes Windows acceptance.
