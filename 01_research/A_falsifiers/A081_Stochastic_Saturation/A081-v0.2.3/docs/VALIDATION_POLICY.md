# A081 v0.2.3 verification gates

- **G0** verifies pinned external SHA-256 source files, A075 exact primary Ruban seed, and Framework freeze manifest (163 files). The local generator is *not* bundled. A075 v0.2.14 is not a replacement for the A075 v0.2.9 Euler provider.
- **G1/G2** require independently executed scientific Euler updates and authentic output manifests. Preflight/plan/device detection do not count. CUDA uses A081's wrapper around generator `TorchField`, so it is a new adapter, not an officially certified upstream CUDA mode.
- **G3** requires same initial seed, marker count, end time, sample times, and framework parity. FP32/complex64 Euler with DD32 tracer compensation is **not** full FP64 Euler.
- **G4** checks energy drift on both backends; a passing energy screen is not sufficient for validity.
- **G5** compares Q at 101 common times with three spatial and three temporal steps. It also checks 2/3-retained core sampling (4 cells per minor radius) and reports core/box sensitivities without calling them convergence. `SCREEN_PASS` refers only to the chosen Q observable, not 3D Euler fields or material-core dynamics.
- **G6** three non-adjacent-vertex nearest-distance minima is only a proxy for nonlocal re-encounters; no collisions, reconnection, or stability claim.
- **G7** true vortex materiality is NOT IMPLEMENTED. No material tube thickness, flux, vorticity transport, topology, or reconnection diagnostics are measured.
- **G8** official framework qualification modes remain NOT_EXECUTED. This package does not register a certification instance.
- **G9** saturation scientific verdict is therefore NOT_EVALUABLE for all current v0.2.3 runs until G7/8 exist.

### Explicit stop criteria

1. SHA mismatch or source missing => STOP before Euler.
2. GPU unavailable or wrong device identity => STOP before costly Python run.
3. CPU or GPU scientific solver nonzero exit, missing manifest or invalid hash => abort remaining scenarios, archive logs.
4. Backend parity fail => abort remaining scenarios.
5. Under-resolved core, insufficient temporal samples, insufficient events, or no material-vorticity transport => refuse physical scientific promotion.
6. Never infer physical saturation from low residuals or from a single coarse grid.

### Model assumptions / falsifiers

- Smooth incompressible inviscid Euler; closed Ruban T(2,3) initial geometry, spectrally smoothed vorticity, periodic computational box, passively advected markers.
- The original particle experiment has externally driven, dissipative collisions in air: its mechanism is not Euler-derived and does not imply any universal saturation law.
- Falsify only the **specific**, explicitly defined observable-level exponential model under numerical and physical qualification, not SST as a whole.

## v0.2.3 output-layout control

`A081_OUTPUT_BASE` defaults to `../A081-v0.2.3_outputs` relative to the version directory.
Each invocation writes a unique `A081-v0.2.3-<UTC_RUN_ID>.zip` plus a `.zip.sha256` checksum sidecar.
External Euler computation is staged under the short `A081_WORK_BASE` path (default system TEMP/a081w),
which avoids Windows WinError 267 caused by deeply nested report paths.
The complete raw numerical staging tree remains available after packaging; no scientific gate is relaxed.

### v0.2.3 resume requirements

- Prior v0.2.2/v0.2.3 `.zip` AND matching `.zip.sha256` must be present.
- Exact source hash and Ruban seed, framework package identity, solver scenario, suite and requested GPU must match.
- Per-backend provider output manifests, scientific execution flags and raw trajectory digest are rechecked.
- Reuse is explicitly tagged as `REUSED_VERIFIED_PREVIOUS_SOLVE` and never counts as a fresh calculation.
- Inconsistent or tampered previous data causes `BLOCKED_RESUME_INTEGRITY`; no new Euler solve begins.
- No previous run can be a source of G7 or G8 certification.
