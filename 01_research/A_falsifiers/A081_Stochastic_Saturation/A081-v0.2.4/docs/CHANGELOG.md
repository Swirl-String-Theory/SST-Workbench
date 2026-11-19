# A081 release history

## v0.2.4 — 12 Nov 2026 — G5 temporal gatepatch

- Fixed temporal fine-to-coarse comparison in `convergence_summary` (no changes to solver or scientific observable).
- Added offline `src.gate_recheck` which requires SHA-256/manifest verified full previous-suite evidence and generates a separate immutable audit archive and PDF. No Euler solver/device required for this operation.
- Added 6 regression tests for convergent/nonconvergent/undersampled time ladders, preserved spatial core-resolution guard, and archive rejection.
- Reassessed uploaded full v0.2.3 12-Nov-2026 archive: all 18 solver artifacts verified; Python and Arc temporal SCREEN_PASS; spatial NOT_RESOLVED; G5 NOT_QUALIFIED. No new Euler/GPU execution.
- Repaired output-version metadata and archival ZIP naming to `A081-v0.2.4-<run-ID>.zip` with sidecar SHA-256.
- External pinned generator v0.4.0, Framework v1.1.2 and A075-v0.2.9 untouched. G7/G8/G9 remain open.

---

# A081 changelog

## v0.2.3 — Python large-grid gate and provenance-verified resume

- `command_cpu()` now passes `--allow-large` **only for N>96 and explicit `--confirm-cost`**.
- New `--resume-from` imports previously passed backend artifacts from v0.2.2/v0.2.3 after SHA-256, scenario, source, provider, and trajectory verification; reused statuses are explicitly distinguishable from new Euler solves.
- Tests use a short Windows-compatible work fixture; actual solver path-limit enforcement is retained.
- Output name defaults to `../A081-v0.2.3_outputs/A081-v0.2.3-<UTC_RUN_ID>.zip`.
- No source pin, Ruban seed, Euler solver, GPU kernel, conservation definition, or physical gate relaxed.
- Build environment has **not** run Euler or GPU; archived prior `N=64/96/128` evidence was reverified offline for reuse.


## v0.2.3 — short-path staging and sibling ZIP outputs

- Default `A081_OUTPUT_BASE=../A081-v0.2.3_outputs` resolved relative to version root.
- Unique archives `A081-v0.2.3-<UTC_RUN_ID>.zip` + `.zip.sha256` (never overwritten).
- Added short-path solver staging via `A081_WORK_BASE` (defaults to system TEMP/a081w) to avoid Windows WinError 267 during generator PDF generation.
- Archive includes raw solver evidence, run ledger, logs and report; staging is retained.
- No physics-model, scientific gate, pinned provider, seed, or dual-validation logic changed.
- External GPU and Python science runs NOT_EXECUTED in this build environment.

## v0.2.1 — numerical qualification workflow and source audit

1. Source-pinned generator v0.4.0, framework v1.1.2, Ruban A075-v0.2.9 seed retained without modifying source hashes. Legacy CPU output folder `EulerTrajectoryResolutionGenerator_v0.2.0-outputs` is explicitly treated as a historical in-module label, not a separate generator source.
2. `smoke`, `convergence`, and `qualification` suites with independent CPU/Arc-or-CUDA evolution per scenario. Device availability is probed **before** expensive Python work, but does not count as validation.
3. Three-level time and space comparisons at common matched times; separate Gaussian core and periodic box parameter sensitivity; nominal and 2/3-retained spatial sampling diagnostics. Fixed `T` within each suite.
4. Strict output hash verification, reference/GPU provenance, no silent CPU fallback, independent PASS/BLOCKED recording per backend, immutable run folders, versioned PDF reports, and output ZIP plus SHA-256.
5. Profile-based optional costly runs protected by `--confirm-cost`. Single scenario runs are engineering-only and cannot close convergence.
6. Saturation analysis remains a model-comparison screen. No material-vorticity proof or official framework qualification asserted.

## Issues carried forward

- G7 material vorticity-transport and G8 official framework certification are **not implemented**.
- Spectral FP32/complex64 and DD32 tracer correction are not native FP64 Euler.
- 3D high-resolution qualification may exceed workstation memory.
- No proof that stochastic triboelectric charging transfers to smooth inviscid Euler.
- The initial Ruban dataset is an *analytic reconstruction* with unreplicated author perturbations, not an experimentally stable solution.

## v0.2.0 prior runs: historical context, not re-executed here

- Intel Arc A770 and Python both executed and matched at `N=32`, `T=0.02`, 11 time samples.
- A prior CUDA attempt terminated with `CUDA_UNAVAILABLE`; no successful CUDA numerical execution.
- N=32 core sampling inadequate. The saturation hypothesis remained UNRESOLVED.
