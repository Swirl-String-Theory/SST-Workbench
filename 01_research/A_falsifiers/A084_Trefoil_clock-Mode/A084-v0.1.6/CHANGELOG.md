## v0.1.6 (12 November 2026)
- Kelvin material-loop circulation quadrature ladder 8/16/32 in one shared evolving Euler field.
- Time-step refinement dt, dt/2, dt/4 at exactly equal final time with initial full field SHA-256 comparison.
- Incremental compact scalar streaming; no 3D history; runtime-only allocation, no RAM estimate veto.
- Resumable create-only campaign with stage SHA-256 validation; no partial-run overwrite.
- Exact stationary shear analytical Lagrangian control and 10 new regression tests.
- N16 software-only campaign executed; N256 heavy campaign and GPU Kelvin tracker NOT EXECUTED.
- G3 UNRESOLVED, G4 BLOCKED; material vortex-tube and continuum Kelvin conservation not certified.

## v0.1.5 (12 November 2026)
- Explicit opt-in N256 real-allocation trial. Conservative memory estimates are advisory only under runtime policy.
- Separate Intel Arc DD32 pair screen and CPU FP64 material tracker trial.
- Timestamped launch logs/receipts, no overwrite, no fake G3/G4 PASS.
- Vendor A080 native source and its source pins unchanged.

# A084-v0.1.4 (2026-11-12)

- Added material Ruban centerline plus cross-section tracers, same-RK4 Euler advection and online Kelvin circulation.
- Added Fox-coloring Alexander determinant, geometric nonlocal clearance, ring area/orientation, vorticity tangent alignment. These are screens, never a physical vortex-tube certificate.
- Replaced the v0.1.3 permissive late-short-time return as **a qualifying criterion** with interior local minimum after an earlier excursion and time threshold. Original legacy scripts are preserved and remain labeled diagnostic.
- Added cyclic shape vs material-label return separation; periodic box lacks continuous rotational symmetry.
- Added automatic unique run directories and create-only outputs; no full 3D history stored.
- CPU only newly executed; native A080 Intel Arc DD32 worker unchanged, v0.1.4 tracker NOT_EXECUTED_GPU.
- G3 UNRESOLVED / G4 BLOCKED; no M/K/G eigenmode or Swirl Clock inference.

---

# A084-v0.1.2 - mandatory telemetry and evidence-first reports

## Problems corrected after user N208 Intel Arc FP32 run

- `run.json` is no longer the only run result: every successful CLI execution automatically emits a PDF diagnostic `FALSIFIER_REPORT.pdf`, a versioned `report_contract.json` compatible with **the user's existing app_07-v0.2.0 schema**, `APP07_STATUS.json` and a checksum inventory.
- Native Intel oneAPI SYCL-DD32 worker output is streamed to the console instead of `capture_output=True`. The unchanged worker sends `[A080][NATIVE-SYCL-DD32] n=... step=... t=...` to stderr every ten steps; progress is translated into A084 heartbeat receipts.
- `HEARTBEAT.json` + append-only `PROGRESS.jsonl` on CPU, PyTorch FP32/FP64 and native DD32 paired lanes. An independent watchdog emits `ALIVE` every eight seconds without falsifying percent-completion during a long GPU kernel.
- A code-level `G2_DIVERGENCE_CONSERVATION` tolerance miss is `FAIL`, not silently `BLOCKED`. Separate high-level hypothesis remains `UNRESOLVED`.
- Original v0.1.0 results can be audited without re-running through `run_audit_uploaded.cmd` (reads a ZIP, SHA-256 binds source, exports app07 contract, writes independent audit `FALSIFIER_REPORT.pdf` and full `contract.pdf`).
- Source-pinned existing A080 native SYCL DD32 Euler research worker is reused, not rewritten. It evolves **two nonlinear fields**, not a tangent-linear eigenmode.
- CPU paired reference is separately executable. An unexecuted Arc backend never becomes PASS.
- New tests for heartbeats, report schema and correct G2 failure interpretation.

## Source and scientific boundaries

This version uses the canonical v1.1.2 and generator v0.4.0 **source/freeze manifest and optional official preflight**, but **has not executed the strict Framework FREEZE/CERTIFY scientific workflow**. For that, a frozen `FALSIFIER_REPORT.tex` scientific protocol and all required machine contracts must be registered in an actual Framework v1.1.2 instance. The offline app_07 v0.2.0 renderer is a presentation layer, not a science certification authority. This release deliberately does not invent a frozen framework instance or claim that A999 DD32 tests are full Euler-DD32 certification.

The uploaded user's N208 Intel XPU FP32 run provides an energy drift of 1.14428585379e-4 and divergence RMS of 2.92091699521e-5 against tolerance 1e-8, so **G2 FAIL** (numerical) and **G4 BLOCKED** (no mode). Neither a physical falsification nor proof of an SST Swirl Clock exists.

## v0.1.3 — G3/G4 and bounded-memory numerical strategy (2026-11-12)

- This new additive version preserves v0.1.2 source and all certified/uncertified evidence separately; native pinned A080 SYCL DD32 vendor source unchanged.
- Adds memory-lean CPU FP64 pseudo-spectral Euler implementation, single-trajectory RK4, streaming grid-translation return diagnostics, translation-relative residual, and matrix-free exact tangent Jacobian action.
- Adds optional bounded-ARPACK instantaneous Ritz spectrum, with explicit frozen-base caveat and NO G4 scientific PASS; future real Floquet requires an independently qualified material periodic orbit.
- Adds analytical Galilean and transverse advection tests, tangent finite-difference consistency, cross-solver field parity and preflight memory planning.
- CPU/Intel GPU remain scientifically separate; the existing native Intel Arc N256 budget is still blocked. No new native DD32 G4 implementation or cross-backend full-field G4 parity is claimed.
- G3 remains UNRESOLVED; G4 stays BLOCKED until material geometry, periodic or relative steady base and adequate convergence are proved.
