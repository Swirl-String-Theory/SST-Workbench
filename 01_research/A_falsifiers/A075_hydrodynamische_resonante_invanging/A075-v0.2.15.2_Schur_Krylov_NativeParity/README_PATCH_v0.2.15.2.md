# A075-v0.2.15.2 - Fourier-symbol Newton-Krylov and independent native GL4 kernels

**Research status:** `FINITE_N_N1280_QUALIFIED_CONTINUUM_UNRESOLVED`.
**Platform status:** `BLOCKED_GPU_NOT_EXECUTED` on the build host. No physical Euler stability or gauge-fixed physical spectrum is claimed.

## Exact dependencies

- Framework: **v1.1.2-CANONICAL_FROZEN** - unmodified and pinned in `provenance/`; standard source SHA validation, technical integration-only. Official FREEZE/BASIC/FULL/CERTIFY **not run** for A075.
- Euler Trajectory Resolution Generator: **v0.4.0** source manifest pinned. Euler dynamics **not executed** here. Distinct from the regularized Ruban filament model.
- Ruban A007 T(2,3) seed: `inputs/a007`, SHA-256 `127de915c8eaae59325b8bd2697a0ab50c71eb1c5cf0a91fc55ed44de70fcc89`.
- Inherited independent `LOCAL_V02151_N1280_001` final state: `inputs/local_v02151/A075_N1280_DIAGNOSED_CANDIDATE.npz`, checked against `SOURCE_PIN.json`.
- Frozen original A075 filament operator SHA-256: `27cad14f87262d496b1f3b3cb0d13b63fff0163e8face210d3463f053f860411`.
- R0 = 1, Gamma = 2pi, delta = 0.05, B0 = 77/500, local Lambda unchanged.

## Algorithm

The old rotating FFT smoother damps modes in which the actual residual remains significant. This patch estimates a two-by-two **complex Fourier symbol** of the exact gauge-fixed Jacobian from eight reproducible broadband JVP probes. For k<=128 it uses a damped complex inverse per k; higher modes use the historical FFT smoother. The two symmetry velocities U, Omega and both gauge equations remain explicit. This preconditioner changes only the linear search coordinates, not the governing equation.

Mathematically the stopping rule is the true **unpreconditioned** residual `||J delta_y + F||2/||F||2 <= 0.02` recomputed with the analytic JVP, not the preconditioned Krylov callback and not a stability diagnostic.

Observed at N1280 (actual Python FP64 experiment): 217 GMRES steps, true linear residual `0.019943501771451037`, Euler-filament-relative-equilibrium proxy residual `4.7512346537111784e-08` -> `9.4830408813133e-10`, phase norm `6.743939023966755e-11`, GL4/GL6 normal-velocity RMS mismatch `1.6464513530166623e-14`, max edge / delta `0.23008016924647923`. These are dimensionless R0=1 measurements. They are **one finite-N filament root, not a continuum Euler equilibrium**.

## Windows: rerun from freshly extracted separate v0.2.15.2 folder

```bat
set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
set "SST_APP07_ROOT=%SST_WORKBENCH_ROOT%\05_apps\app_07_PDF_Diagnozer_Analyser_Visualizer\app_07-v0.2.0"
set "SST_EULER_GENERATOR_ROOT=C:\path\to\EulerTrajectoryResolutionGenerator_v0.4.0"
python -m pip install -r requirements.txt
python -m pip install "numba>=0.61,<1"
run_all.cmd SELFTEST
run_all.cmd VERIFY
run_all.cmd BASIS_VERIFY
run_all.cmd EULER_VERIFY "%SST_EULER_GENERATOR_ROOT%"
run_all.cmd PATCH_PILOT LOCAL_N1280_SYMBOL_WIN_001
set "A075_RUN=%CD%\A075_Hydrodynamische_Resonante_Invanging_v0.2.15.2-outputs\LOCAL_N1280_SYMBOL_WIN_001"
run_all.cmd PARITY_CPP "%A075_RUN%"
rem On a machine with NVIDIA CUDA toolkit and GTX 1060 (real native float64):
run_all.cmd PARITY_CUDA_FP64 "%A075_RUN%"
rem OR on Intel Arc with Intel oneAPI DPC++ icpx (real GPU float-float DD32):
run_all.cmd PARITY_INTEL_DD32 "%A075_RUN%"
run_all.cmd NATIVE_COLLECT "%A075_RUN%"
run_all.cmd REPORT_PATCH "%A075_RUN%"
```

**C++:** compile with g++, clang++ or Visual Studio `cl.exe` in a developer console. Intel must have `icpx` in PATH. CUDA must have `nvcc` in PATH. These are **native, independent compiled pairwise finite-core interaction sum implementations**; the host generates identical GL4 quadrature source points and tangent weights. Neither is currently a full C++/GPU Newton or Euler code. The GPU backends reject missing device/toolchain with nonzero exit; no CPU fallback.

The native fields were calculated on identical `input.bin` arrays and compared against independent Python NumPy FP64, with JSON receipts containing source/input/output/executable SHA-256. The build host executed **C++17 FP64 PASS** with relative L2 parity `1.1463542421468605e-16` on the new N1280 root. NVIDIA CUDA (`NVCC_UNAVAILABLE`) and Intel SYCL (`ONEAPI_ICPX_UNAVAILABLE`) were **NOT_EXECUTED**. Test and report statuses are not upgraded from source presence.

## Evidence and next gates

The run output contains the last accepted N1280 `npz`, GMRES/shape curves, separate native output and immutable receipts, source/protocol references, gate ledger, app_07 v0.2.0 16-page report and exact JSON contract. The app only renders: `framework_certification_performed=false` and `physics_computation_performed=false`.

Next: real GPU parity on Windows; a full independent GPU/C++ solver and scientific lane parity; independently optimized GL4/GL6 N1536/N2048 roots and core/shape convergences; then correct eigenvalue spectrum after continuum qualification. **NEVER** certify spectrum from one root.

## Single command on Windows

`RUN_PATCH_ALL.cmd LOCAL_N1280_WIN_001` performs source verification, the local Newton pilot, native C++ parity, BOTH Intel and CUDA real device attempts, backend receipt consolidation, and app_07 reporting; it returns exit code 3 if neither GPU actually computes. A nonzero exit never relabels a field kernel as a full scientific solver.
