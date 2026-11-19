# A083-v0.1.3: actual G10 backend integration

## Scope
- H0 synthetic magnetostatic control only, never SST physical confirmation.
- Independent field kernels: NumPy FP64, C++17 pybind11 FP64, Intel Arc SYCL FP32x2 DD32.
- Native GPU scientific code extends `native/cpp/sycl_worker.cpp` with wire-command 10 while preserving upstream wire/probe commands. Exact Framework 1.1.2 under `_sst_runtime` is unchanged.
- GPU device probe and binary existence are necessary but not sufficient for G10.

## Windows install and execution
1. Extract SOURCE.zip under SST-Workbench/01_research/A_falsifiers, beside older A083 versions.
2. Extract OWNER_PRIVATE.zip into the same family folder. Keep private ZIP offline; never upload to public Git/Drive.
3. Open cmd in the new A083-v0.1.3 folder.
4. `install_requirements.cmd`
5. `run_a083_reference.cmd`
6. `run_a083_cpp_reference.cmd`
7. `run_all.cmd BACKEND_PREFLIGHT`
8. `run_all.cmd FREEZE`
9. `run_all.cmd FULL` (Intel Arc is the configured provider).
10. `run_a083_visualizer.cmd` after FULL, which should load the current gate ledger if present.

## Outputs
Official outputs: `../diamagnetic_optical_levitation_v0.1.3-outputs__<RUN_ID>_BLIND.zip`, adjacent PDF, SHA-256.
The full backend science artifacts, if actual execution occurs, reside under the official run output `backend_science/{py,cpp,gpu}.json` and `AUTO_BACKEND_MATRIX.json`.
On systems without a native Intel compiler/GPU, GPU is NOT_EXECUTED and G10 remains UNRESOLVED (FULL exit 3 expected).

## Epistemic guardrails
G10 PASS means exact-input independent synthetic-field numerical parity only. No measured data, no laser, no SST constitutive law. No reveal.
