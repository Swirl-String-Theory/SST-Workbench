# A080-v0.3.5 — Rebuild and execution validation

**Date:** 2026-11-06. **Overall scientific status:** UNRESOLVED.

| Check | Observation | Authority |
| --- | --- | --- |
| Fresh v0.3.5 create-only version from v0.3.2 generated using the uploaded Framework v1.1.2 ZIP; 165 unchanged framework files | SOURCE/DEVELOPMENT |
| Original runtime integrity | 165/165 files match embedded `RUNTIME_SNAPSHOT_MANIFEST.json` | PASS |
| Source integrity | All files in `SOURCE_BUNDLE_MANIFEST.json` match | PASS |
| Local tests without compiled extension | 28 passed; four native tests skipped (initial source validation before native compile) | PASS for executed checks only |
| C++17 native compilation in this v0.3.5 environment | Not attempted: pybind11 unavailable; preflight reports C++ BLOCKED | NOT_EXECUTED_V033 |
| Python vs C++ solver tests | Not run on this build host for v0.3.5; prior v0.3.2 source identical | NOT_EXECUTED_V033 |
| Official Framework `FREEZE` | PASS in isolated clean copy; frozen protocol SHA recorded separately | PROTOCOL_TEST_PASS |
| Official Framework `BASIC` | G1 generator API reference PASS; report/BLIND ZIP generated; exit code 3 from missing native C++ and Intel GPU on this host | EXECUTED_BLOCKED |
| Windows batch scripts | Static review and regression tests only; no Windows CMD executed in this environment | NOT_EXECUTED_ON_WINDOWS |
| Actual Intel Arc XPU full Euler GPU science | No Intel Arc device available on build host | NOT_EXECUTED |
| Euler Trajectory Resolution Generator v0.4.0 | Exact Windows path preset; local host uses SHA-verified 3-file embedded original source; API `rk4_shared` executed with relative field error 1.19e-18 | REFERENCE_ONE_STEP_PASS |
| Physical conclusions | Spatial/time/core limits, circulation, realized winding, GPU FP32 versus C++ FP64 growth-rate parity not closed | UNRESOLVED |

The Windows command-launcher intentionally does not run `gpu_env_setup.cmd` implicitly. This avoids the v0.3.1 invalid quoted `--activation` path before `FREEZE`. Optional environment setup uses `auto "%~dp0."` (no trailing backslash next to closing quote). The embedded runtime is byte-exact and never patched, even when its automated environment manager differs from expectation.

Stop on failed `verify_selfcontained.py`, failed native C++ compiler/ABI probe, absent torch XPU device, or a failing backend execution receipt. A positive two-backend execution contract does not close scientific gates.

## Additional v0.3.5 source-gate requirements

- EULER_CHECK: validate complete 208-file v0.4.0 external installation, otherwise embedded hash-pinned three-file original source subset.
- EULER_API_CHECK: actual v0.4.0 `resolver.run.rk4_shared` reference cross-check of A080 periodic field and tracers; NOT a production solver.
- G1: source verification + API one-step reference executed; do not promote this to spatial/temporal convergence, production provider or second backend.


## v0.3.5 precision lanes
- New CPU-only mathematical tests check double-single FFT against NumPy FP64,
  inverse FFT, double-single arithmetic, one Euler RK4 step against torch CPU FP64.
- Intel Arc DD32 source executable via `run_gpu_dd32.cmd`; ACTUAL XPU HARDWARE:
  NOT_RUN. Native framework SYCL worker scientific Euler identity: NOT_IMPLEMENTED.
- NVIDIA GTX1060 CUDA FP64 via separate CUDA12.6/Pascal environment;
  ACTUAL CUDA HARDWARE: NOT_RUN. Native framework CUDA worker Euler identity:
  NOT_IMPLEMENTED.
- No external template dependency. All supplementary runs write distinct,
  non-certified diagnostic output archives, without modifying frozen protocol.

### v0.3.5 CUDA attribute regression
Confirmed `TorchEuler.torch` in place of invalid `TorchEuler.t`, including in finite-state checks. The tests execute CPU-only FP64 Euler n=0,+2 and compare with the baseline TorchEuler implementation. No real CUDA/Intel execution on this build machine.
