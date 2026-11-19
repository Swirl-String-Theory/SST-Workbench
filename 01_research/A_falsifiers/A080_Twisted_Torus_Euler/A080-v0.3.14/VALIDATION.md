## A080-v0.3.14 — Evolved Intel GPU velocity snapshots

- Source-level and CPU-only tests: see regression summary in release package.
- Intel Arc C++/SYCL oneAPI worker compile, execution, snapshot integrity on hardware: **NOT_EXECUTED here**.
- Native C++ FP64 reference snapshots, NVIDIA CUDA FP64 snapshot parity: **NOT_EXECUTED**.
- Evolved host fieldline traces, advected/reconstructed material centreline, tube isotopy, integer winding: **UNRESOLVED / NOT_EXECUTED**.
- Framework runtime v1.1.2 unchanged. No pre-existing research lane gains certification.
- Snapshot-enabled RK4 partitions may differ from previous v0.3.13 growth runs; compare only matched runs.

# A080-v0.3.13 — WG13 projected-vorticity field-line winding

- All v0.3.12 + Framework v1.1.2 code preserved byte-identically except
  host-facing versioning, instrumentation, report text, and research receipt tooling.
- New gate traces **curl of actual projected initial Euler velocity**, not raw pitch.
- Host N=64/box 3.2/core 0.12, seven twists, eight seeds per twist, two
  circuits: **56/56 finite-pass measured** using cubic interpolation + RK4.
  Effective rotation relative to n=0: n=-3:-3.01308, -2:-1.99084,
  -1:-0.99056, +1:+1.00504, +2:+1.99791, +3:+2.98624. These are
  descriptive finite-grid results, not exact integer invariants.
- Initial projected vortex lines are measured at **t=0 only**, not at
  t>0 during the full Euler run. Field-line topology/closure, refinement,
  independent backend and G8 remain **UNRESOLVED**.
- Controlled same-configuration N=64→128 (n=0,±1) tracer comparison:
  **PASS_NUMERICAL_DIAGNOSTIC_ONLY**, maximum absolute rotation-number
  shift 0.01136301787 turns; no closed-orbit/topology certification.
- Native Intel hardware execution **NOT_EXECUTED in this release build host**.
- Python validation: 103 passed, 4 skipped in packaging-host environment;
  additional regressions cover analytic known twist, signed mirror-parity,
  underresolved-core exposure, output hashes, and framework PDF generator.
- New standalone reports compile with embedded Framework 1.1.2 and emit
  create-only REPORT.pdf, matching PDF sidecar, hashed ZIP manifest.
- Prior v0.3.11 and v0.3.12 artifacts and private protocols unchanged.

# A080-v0.3.12 — Chirality-sign research gate

New CS01–CS04 are deterministic source/field/short-time mirror diagnostics. Full G8 actual vorticity-line topology remains UNRESOLVED. Native C++/SYCL Euler kernel and DD32 arithmetic retained byte-identically. No Arc/CUDA hardware execution in this build environment.

# A080-v0.3.11 — Native SYCL DD32 host-input fix

This release fixes a user-observed **pre-science** exception: `KeyError: 'perturbation_mode'`.
It changes only host launcher input selection, CLI options, source/protocol metadata, and tests; native C++/SYCL Euler source and DD32 arithmetic are byte-identical to v0.3.10. No native Intel GPU Euler hardware run was performed during packaging. Framework v1.1.2 embedded runtime is unchanged.

# A080-v0.3.10 Native SYCL DD32 optimization validation

**Scope:** new opt-in native C++/SYCL full Euler DD32 worker, not an
attested Framework 1.1.2 native worker. GPU hardware speedup and numerical
parity remain NOT_EXECUTED on this Linux build host; status UNRESOLVED.

| Gate | Current local result |
|---|---|
| Embedded Framework v1.1.2 | 165/165 unchanged; PASS |
| Owned source manifest | 89/89 hash-matched; PASS |
| Python tests | 66 PASS, 4 SKIP (require locally built C++ extension) |
| Native DD32 arithmetic smoke | Compiled with standard C++17 and passed on CPU; NOT GPU SCIENCE |
| Intel oneAPI DPC++ compile | NOT_EXECUTED: compiler unavailable on build host |
| Intel Arc A770 16 GB SYCL execution | NOT_EXECUTED |
| Native vs CUDA FP64 parity | NOT_EXECUTED |
| Native vs PyTorch-DD32 timing | NOT_EXECUTED |
| Off-instance Framework FREEZE | PASS, only on disposable copy |
| Framework LaTeX report compile (v0.3.10) | PASS, synthetic NOT_EXECUTED case; no device evidence |
| Physical swirl-stability inference | UNRESOLVED |

`run_gpu_dd32_native.cmd` is a separate native opt-in path.
`run_gpu_dd32.cmd` (old DD32 PyTorch) and `run_gpu_cuda_fp64.cmd` are
unchanged, as is the original C++17 FP64 solver. The official Framework
2-of-3 science admission is not promoted by this exploratory lane.

**Execution order on user hardware:** `build_native_dd32.cmd --probe-only`,
`build_native_dd32.cmd`, `run_gpu_dd32_native.cmd --preflight-only`,
then N=16 n=0,+2. Require matching six raw observation timestamps and
compare with CUDA FP64 before attempting N=32/64/128. Device runtime or
compiler failure is BLOCKED/NOT_EXECUTED, never PASS.

The new executable is compiled from source on the user machine. Its SHA-256,
source/hash and build compiler receipt are recorded. No prebuilt binary
or Intel device output is included in this release.

# A080-v0.3.8 — Build and test ledger

Scientific conclusion: `UNRESOLVED_DIAGNOSTIC_ONLY`. Framework v1.1.2 files
are byte-exact and never modified. Euler Generator v0.4.0 `rk4_shared`
reference check is not the production A080 provider. Source manifest hashes
will be computed and frozen when packaging.

| Gate | Local evidence | Status |
|---|---|---|
| Runtime manifest | original embedded runtime, 165 files | PASS: verified before ZIP assembly |
| Source manifest | all owned sources including new measurement and audit | PASS: verified before ZIP assembly |
| Python tests | including synthetic mocked CUDA math without hardware claims | PASS (see build transcript) |
| CPU Python Euler two-twist real-data smoke | N=16, T=0.035, exact six observation times | EXECUTED |
| C++ module compilation | no pybind11 build environment on this host | NOT_EXECUTED |
| Intel Arc A770 DD32 v0.3.8 | device unavailable on build host | NOT_EXECUTED |
| NVIDIA GTX 1060 CUDA FP64 v0.3.8 | device unavailable on build host | NOT_EXECUTED |
| Framework FREEZE in disposable clean copy | protocol bundle SHA-256 `768b39db6866f941b869c38a9af6d938d4702463e87a356744297e27fd00bb8a` | PASS (isolated copy) |
| Actual stability hypothesis, core convergence and winding | independent qualified tests absent | UNRESOLVED |

## New science protocol

A080-GROWTH-FIT-3 uses the six real integrated observation times
`[0.30,0.40,0.50,0.60,0.70,0.80]*T`; each full Euler integrator clips RK4
time steps to these times. Primary `sigma` is never evaluated on interpolated
points. Every case records the exact raw indices, timestamps, source raw
trajectory SHA-256, fit evidence SHA-256, observation contract SHA-256 and
unmodified raw arrays. A time-step comparison cannot PASS if six actual
observations, physics parameters, or backend identity mismatch.

Historic v0.3.5 and v0.3.6 data can be compared in read-only mode with the
new six-time observable *only if those exact timestamps exist*. Any old v0.3.6
12-interpolated-point fit is a descriptive secondary diagnostic; it is not
promoted to an independent real measurement. Historical and v0.3.8 RK4 step
partitions differ, so inter-version differences are not a controlled physics
convergence experiment.

## Known blockers

- The A080 primary full C++/GPU Framework route's GPU remains FP32 screening;
  the experimental Intel DD32 and NVIDIA CUDA FP64 Euler routes are not
  attested native Framework workers.
- Euler Generator v0.4.0 provides only a one-step A080 reference cross-check;
  its full A075/A077 provider registry was not modified.
- N=32 baseline uses a 0.25 normalized core in a 5.0 box; nominal core
  overlap and core under-resolution are not fixed in this release.
- Separate native Windows/MSVC and on-device GPU tests remain required.

## Final build checks (2026-11-07)

- Embedded Framework source: 165/165 byte-exact to v0.3.6, source manifest: 75/75 PASS.
- `python -m pytest -q tests_a080`: **55 passed, 4 skipped**; skipped tests require native pybind11 C++ module.
- Python NumPy Euler n=0,+2 N=16 smoke executed to T=0.035, six matched actual raw timestamps on each case.
- `python run_instance.py FREEZE` on a separate clean source copy: PASS; its preregistration belongs only to that test copy.
- Intel Arc DD32, NVIDIA CUDA FP64 on real GPU hardware: NOT_EXECUTED in this build environment.
- Scientific stability, topology, spatial/finite-core convergence: UNRESOLVED.


## v0.3.8 reporting qualification

- No modification of the v1.1.2 runtime or A080 Euler and growth-fit kernels.
- Standalone CUDA/Intel runs create immutable run-scoped PDFs from the actual
  run data and the stored scientific protocol. Rendering success is **not**
  native SYCL/CUDA worker attestation and **not** evidence of physics.
- The ReportLab fallback is explicitly DEGRADED_DIAGNOSTIC_ONLY.
- Historical reports are POSTHOC_DIAGNOSTIC_ONLY and retain the original
  source run version and full archive SHA-256.

## v0.3.10 — Windows oneAPI exceptions toolchain build repair

- Root cause from user Windows compiler output: `icx -fsycl` compiled host C++ with exceptions disabled, rejecting `throw` at argument parsing, I/O and host orchestration.
- Build path now prefers `icx-cl -fsycl /EHsc /fp:precise`; any fall back must pass a dedicated SYCL+host exceptions *compile* canary first.
- `--toolchain-check` is compile-only, not hardware proof; native Intel SYCL science remains NOT_EXECUTED in the packaging environment.
- Failed compilation and failed device probes do not publish a binary.
- Scientific kernels and Framework runtime unchanged relative to v0.3.9 (except a version comment and report source version labels).
- 71 unit/regression tests passed, four optional native pybind11 tests skipped on packaging host.
- Intel oneAPI actual build, Intel Arc device probe, and numeric parity: UNTESTED here, must be run locally.
