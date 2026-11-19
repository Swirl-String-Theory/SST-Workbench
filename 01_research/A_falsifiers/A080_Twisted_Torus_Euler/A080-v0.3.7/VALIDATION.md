# A080-v0.3.7 — Build and test ledger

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
| Intel Arc A770 DD32 v0.3.7 | device unavailable on build host | NOT_EXECUTED |
| NVIDIA GTX 1060 CUDA FP64 v0.3.7 | device unavailable on build host | NOT_EXECUTED |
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
promoted to an independent real measurement. Historical and v0.3.7 RK4 step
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
