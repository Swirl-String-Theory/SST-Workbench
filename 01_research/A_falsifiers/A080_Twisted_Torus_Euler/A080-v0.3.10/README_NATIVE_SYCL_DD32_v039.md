# A080 v0.3.10 — Optional native C++/Intel SYCL DD32 Euler lane

**Status: EXPERIMENTAL / BUILD-UNTESTED ON INTEL ARC / SCIENCE UNRESOLVED.**
This is an *opt-in* performance investigation, **not** a certified or measured acceleration.

## Architecture

The original `run_gpu_dd32.cmd` (PyTorch XPU-DD32) and
`run_gpu_cuda_fp64.cmd` (NVIDIA CUDA-FP64) are unchanged. A new native path
`run_gpu_dd32_native.cmd` drives a standalone native Intel oneAPI C++/SYCL
worker. Python creates initial fields using the same analytic Ruban seed as
A080, serializes them once and runs a native executable. The executable keeps
both Euler states and Fourier intermediates on the Intel GPU. Its DD32 FFT uses
one SYCL work-group per axis-aligned transform line, in *local memory*, with
all radix-2 butterfly stages fused into one kernel for that line. The solver
also implements the spectral Leray projection, vorticity curl, nonlinear
cross product, and paired RK4 (4th-order Runge–Kutta) integration. Every run
keeps six actually integrated observation times (0.3...0.8)*T for the
A080-GROWTH-FIT-3 contract.

This is *not* the original Framework v1.1.2 native SYCL Biot–Savart worker and
**must not** be tagged as framework-worker-attested. Device Euler math is
binary32x2 (DD32); host float64 preprocessing, CFL readout, and conservation
statistics are disclosed. Numerical agreement and actual speed improvement
must be measured on hardware. Unlike the PyTorch FFT, this route never uses
`torch.fft` or Python per-butterfly dispatch. It also never silently falls
back to CPU or FP32.

## Windows build (Intel oneAPI Base Toolkit required)

Open **Intel oneAPI command prompt** (or initialize oneAPI `setvars.bat`). The
standalone `icx -fsycl` compiler must be available in that shell.

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\A080-v0.3.10
python verify_selfcontained.py
python -m pytest -q tests_a080
build_native_dd32.cmd --probe-only
build_native_dd32.cmd
run_gpu_dd32_native.cmd --preflight-only
```

Native execution starts only if an Intel SYCL GPU device is found. Do not
assume that success of the existing PyTorch XPU installation implies oneAPI
DPC++ development tools are installed. A failed build/probe must remain
`BLOCKED` / `NOT_EXECUTED`.

## First small run (compare to CUDA FP64)

```bat
run_gpu_dd32_native.cmd --N 16 --n-values 0,+2 --t-end 0.035 --dt-max 0.0035 --box 5 --core 0.25 --epsilon 0.0001 --samples 256
```

Then, **only if source compilation and a full small numerical parity check
succeed**, repeat at `N=32`, `N=64`, and eventually `N=128` on the Arc A770.
For the larger box-3.2/core-0.12 geometry use identical physics arguments
for native Arc and NVIDIA CUDA. Do not compare `N=32` with an automatically
changed box/core at `N=64`; those would be distinct physical problems.

```bat
run_gpu_dd32_native.cmd --N 64 --n-values 0,+2 --t-end 0.035 --dt-max 0.00175 --box 3.2 --core 0.12 --epsilon 0.00001 --samples 1024
```

`N>64` requires `--allow-expensive`. The 16 GB Arc may support larger grids,
but device memory and execution time have not been measured for this worker.

## Integrity, safety and reporting

- The full Framework 1.1.2 runtime is unchanged and self-contained.
- Native source, binary SHA-256, compiler command, device probe, input
  configuration, and per-twist raw trajectory hashes are preserved.
- The native executable is built locally and **is not included as a binary**.
- New runs create a unique output folder, create-only ZIP, checksum, and PDF
  from the embedded Framework LaTeX source. This remains a **diagnostic** PDF,
  not a Framework `FULL` certification.
- No scientific PASS is reported before device execution, numerical parity,
  energy/helicity/divergence diagnostics, spatial/temporal/core convergence,
  and topology/winding assessment.
- The GTX 1060 CUDA-FP64 route and original native C++ FP64 reference remain
  available for independent comparisons.

## Known limits

1. The SYCL worker was authored and the portable DD32 arithmetic CPU
   tests were executed, but **it was not compiled or run with Intel oneAPI**
   on the build host. GPU parity/performance status is `NOT_EXECUTED`.
2. Some compilers may require minor flag or platform adjustments. Treat
   build errors as blockers, never software-reported GPU PASS.
3. Native SYCL may be faster than PyTorch DD32, but performance is unknown
   until the same geometry and time interval are benchmarked side-by-side.
4. This patch does **not** establish physical twist stabilization.
