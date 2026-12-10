# A054-v0.6.1 — FULL + Intel Arc DD32 + app_07

**Status:** diagnostic patch candidate; not a new registered or certified falsifier release. The v0.6.0 source, original commitments, E011/E013 admission and historical output are not overwritten. The patch extends the previous FULL/App07 diagnostic overlay. Framework target is **SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV**, not an arbitrary 1.1.2 build. The checked release metadata says same-byte Windows hardware acceptance is pending. No new GPU evidence is claimed by this package.

## Run (Windows)

Extract the ZIP to a separate directory. Do not copy over A054-v0.6.0. In that directory:

```cmd
run_00_install.cmd
test_patch.cmd
run_full_dd32_app07.cmd --preflight-only
run_full_dd32_app07.cmd
```

The launchers locate `.sst-workbench-root` above the patch and use `<Workbench>/.venv/Scripts/python.exe` directly for install, tests and FULL. No PATH Python or `py -3.14` fallback. Python 3.14 is the original baseline; Python >=3.11 is admitted by the launcher but other interpreter versions are not validated here. `run_00_install.cmd` installs the listed dependencies into the selected existing venv without `--upgrade`; it never installs globally. The test and FULL launchers check imports before execution. Set `A054_PYTHON` to an existing venv interpreter to override; set `A054_WORKBENCH_ROOT` if extracting outside Workbench. Use the same Workbench root for all commands. Intel oneAPI DPC++ (`icpx`), Visual Studio C++/Windows SDK, Level Zero driver and Intel Arc A770, and a working LaTeX `pdflatex` or `lualatex` installation are required. The framework's actual Windows oneAPI/MSVC environment helpers are called by the GPU builder; no arbitrary pip installation or driver changes are performed. The patch automatically discovers one v0.6.0 instance and one RC2 directory. The supplied central env_registry.toml points APP07 to v0.2.0; this patch intentionally retains its pinned v0.2.1 report API/schema and does not edit the registry or .env. Override explicit paths if needed:

```cmd
run_full_dd32_app07.cmd --workbench "C:\workspace\projects\SST-Workbench" --framework "C:\path\to\SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV" --instance "C:\path\to\A054-v0.6.0" --app07 "C:\path\to\app_07-v0.2.1"
```

`--preflight-only` verifies parent commitments and exact RC2 package bytes; it does not compile/run GPU or certify science. The original pinned Framework v1.0.10 files are checked as historical source evidence only, not imported. A modified/repacked framework manifest, wrong location, wrong hashes, incompatible parent or app07 schema causes a stop; do not regenerate pins to bypass an integrity failure. The app07 path defaults to `05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer/app_07-v0.2.1`.

## Two separate numerical lanes

- Python/NumPy FP64 full reference and existing C++/pybind11 OpenMP FP64 common-energy parity on all five admitted source carriers (parent threshold 1e-10).
- A separate FULL variational selector on each carrier using the Intel Arc A770 Level Zero SYCL DD32 energy worker. Every energy call in the selector and constrained potential (including finite-difference gradient, Armijo, Hessian eps/2/4 and nonlinear reduced ringdown when eligible) is redirected to that worker. The CPU still performs resampling/reach normalization, Bishop basis, finite differences, eigensolve, optimizer control and ringdown time integration; this is **GPU-energy / host-orchestrated screening**, not a fully device-resident solver. GPU worker errors are propagated, not replaced by CPU calculations. Same-state CPU comparisons are deliberately separate diagnostics.
- The GPU kernel computes the actual A054 regularized midpoint line-energy dot-product kernel, not the framework Biot–Savart velocity kernel. FP64 host segment midpoints/edges are split into `(hi,lo)` FP32 pairs; device row interactions and final reduction are DD32. The DD32 arithmetic is extracted verbatim from the verified RC2 template `native/cpp/sycl_worker.cpp` (source hash in provenance). Build flags match framework `-fsycl -fsycl-device-code-split=per_kernel -O3 -std=c++17 -fp-model=precise`; no fast math. No CPU/iGPU/NVIDIA fallback. Binary IPC checks request IDs and finite output, caps interaction work and times out GPU replies. GPU device name, driver, worker hashes, compiler flags, device timing and IPC-inclusive timing are recorded.

## G6 screening criteria (new diagnostic policy)

All five carriers must complete fresh DD32 energy-backed trajectories and have finite source/endpoint energy-matrix comparisons. Relative-L2 energy error must be <= 1e-8; common-source finite-difference gradient error <= 2e-6 and Hessian error <= 2e-4. The latter two are scaled by max(reference energy magnitude, reference derivative norm, 1e-30); Hessian uses Frobenius norm. These are **new predeclared engineering screening thresholds**, not A054 science thresholds or measured accuracy. The reference derivatives are computed at the same projected source state, at the registered FULL epsilon, and do not replace the per-endpoint Hessian convergence sweep. Unresolved optimizers or objective consistency failure prevent G6 PASS. A numerical discrepancy is screening FAIL, not physical falsification. Incomplete/missing GPU execution is UNRESOLVED / NOT_EXECUTED; the App07 report displays NOT_EXECUTED where appropriate. No G6 PASS based on a framework smoke test or archived artifact. CPU and GPU trajectories need not be identical; nonlinear branch sensitivity remains diagnostic. G6 cannot promote physics or qualify the A057 handoff.

## Scope and outputs

The existing FULL parameters (N=128, modes=3, 12 iterations, 20 backtracks, eps=.0125, stationarity=.05, Hessian tolerance=.15, 192 ringdown steps) remain byte-exact. Only five existing E013-admitted Gilbert carriers are used. The missing 6_2 confirmation topology and independent-provider replication remain unresolved. No automatic reveal, global discovery, pilot promotion, registry edits or A057 handoff. No hard 120-minute wall-clock cap (the previous cap was for BASIC); no automatic reruns. This is a separate diagnostic freeze, not framework science FREEZE or a release authorization for the entire E013 population.

Output is written alongside the parent instance under `diagnostic_v0.6.1_dd32_app07/A054_v0.6.1_FULL_DD32_<run-id>/`. Key files: `PATCH_FREEZE.json`, `GATE_LEDGER.json`, `NATIVE_PARITY.json`, `A054_STATE_SELECTION_RESULTS.jsonl`, `DD32_SCREENING.json`, `DD32_STATE_SELECTION_RESULTS.jsonl`, `DD32_BUILD.json`, `DD32_BUILD.log`, `DD32_WORKER.log`, `dd32_state_candidates/`, `BACKEND_MANIFEST.json`, `RUN_SUMMARY.json`, `report_contract.json`, `report_request.json`, `report_response.json`, `app07_report/report.pdf`, `app07_report/contract.pdf`, `OUTPUT_MANIFEST.json`, result ZIP + SHA-256. Report PDF is produced by app07's offline API 1.0.0, using the actual gate evidence and separate CPU/GPU series when measured. Failed GPU compilation/execution still allows the CPU diagnostic report and evidence archive if reporting works. Exit 0 requires completed evaluators, rendered report and G6 screening PASS; it is **not scientific certification**. Exit 2 signals incomplete/failed screening or infrastructure/reporting failure; inspect ledger and output.

## Validation and limitations

See VALIDATION.txt. Python tests run on synthetic fixtures, not the actual five-carrier campaign. Windows SYCL compilation, Intel Arc execution, native OpenMP execution and end-to-end App07 PDF rendering for this patch are NOT RUN here. No actual device parity numbers exist yet. Package includes a standalone source overlay, not a fully installed Workbench or modified framework. The historical parent pins and release manifests must be available locally.

## Environment-only hotfix

No science/GPU Python source, C++ kernel or frozen parent thresholds were changed. PATCH_MANIFEST.json was regenerated for the changed launchers and added dependency files. Existing original patch archives and run results remain unchanged.
