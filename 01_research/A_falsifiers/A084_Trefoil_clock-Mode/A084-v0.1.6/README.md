# A084-v0.1.6

**START HERE:** `README_KELVIN_v016.md`. N=256 Kelvin convergence before long G3; CPU-only diagnostic, G3 UNRESOLVED, G4 BLOCKED. Original A080 DD32 worker unchanged.

---

# A084-v0.1.5

**Start here:** [README_N256_RUNTIME_v015.md](README_N256_RUNTIME_v015.md).

All v0.1.4 scientific limitations and baseline tooling remain applicable.

# A084-v0.1.4 — material-tracer G3 development update

**START HERE:** `README_G3_MATERIAL_v014.md`. This folder is a versioned copy of v0.1.3 plus an additive material Euler tracker; the legacy README below is retained for provenance. Scientific state G3 UNRESOLVED / G4 BLOCKED.

---

# A084-v0.1.2: heartbeat, canonical report handoff, native DD32

**Status: DEVELOPMENT.** This is a source-preserving repair of A084-v0.1.0, building on v0.1.1's pinned native A080 Euler DD32 worker. Original results and sources are not overwritten. This v0.1.2 is **NOT** an official Framework v1.1.2 FREEZE/CERTIFY campaign.

## Immediate Windows usage

Open an Intel oneAPI developer command prompt and place this folder alongside `A084-v0.1.0`.

```bat
python -m pip install -r requirements.txt
run_all.cmd
run_dd32_preflight.cmd
build_dd32_native.cmd --toolchain-check
build_dd32_native.cmd
run_cpu_pair_smoke.cmd
run_dd32_smoke.cmd
```

The native DD32 FFT allows power-of-two N only. The provided default Intel test is deliberately **N16 screening**, not a resolved physical Ruban qualification. N128 is a separate memory screen, while N256 may exceed 16 GiB VRAM. Never override the memory gate or quietly reuse N208 FP32 as DD32.

## Progress and PDFs (now automatic)

Each CLI run creates `HEARTBEAT.json`, `PROGRESS.jsonl` and (on successful run) `report_contract.json`, `FALSIFIER_REPORT.pdf`, `APP07_STATUS.json` and `OUTPUT_MANIFEST.json`.  During a long GPU call the watchdog prints ALIVE but never invents progress. If a simulation fails after initializing, the heartbeat is marked FAILED; the Python/Torch runner also attempts a failed-run PDF.

The local diagnostic PDF is produced even when app_07 is unavailable. To use your **existing app_07-v0.2.0** rendering service, define its actual installed source directory (must contain the `app07/` package):

```bat
set "SST_APP07_ROOT=C:\path\to\app_07-v0.2.0"
```

The reporter then invokes `python -m app07 render` with the versioned contract, and stores the resulting app07 files in an `app07_output` subdirectory. It checks the process exit code. Schema is pinned in `docs/report_contract_v1.schema.json`. The renderer does not qualify scientific gates.

Audit your original GPU archive without re-running Euler:

```bat
run_audit_uploaded.cmd "C:\path\to\A084-v0.1.0_outputs.zip"
```

Read `docs/FRAMEWORK_AND_APP07_CONTRACT.md` and `CHANGELOG.md`. The user-supplied Intel Arc N208 FP32 execution has **numerical G2 FAIL** because div RMS = 2.9209e-5 exceeds the original 1e-8 tolerance; the physical eigenmode remains UNRESOLVED.

---

# A084 Trefoil Clock-Mode falsifier — v0.1.2

**State: DEVELOPMENT / source-built / physical hypothesis UNRESOLVED.** Installs beside the immutable A084-v0.1.0. Does not modify the frozen Canonical Framework v1.1.2 or Euler Trajectory Generator v0.4.0.

## What is actually new

- Native **Intel oneAPI SYCL DD32 full 3D pseudo-spectral Euler** integration using **unchanged, source-verified code** from the user's A080-v0.3.11 experimental research worker. This is **not** the framework A999 Biot–Savart worker, and framework A999 validation is not falsely reinterpreted as proof of full Euler DD32 accuracy.
- `native_dd32_bridge.py` constructs an A084 Ruban T(2,3) core field, plus independent periodic shear background, plus a physical kick from an analytically perturbed trefoil. Input is nine `float64` arrays in the exact format accepted by the existing native worker. Cases `n=0,+1,-1` provide unforced **fully coupled** Euler runs: none of the background flow is frozen.
- The vendor worker advances **two complete nonlinear Euler systems per case** (with and without the kick) and reports state-space separation. **This is NOT the tangent-linear eigenmode method** and does NOT measure an isolated intrinsic frequency. Only the original CPU and Torch solver include the exact tangent-linear code; the native pair lane is a new complementary diagnostic.
- Separate CPU NumPy FP64 paired-Euler reference for matching initial fields, same observables and time events. CPU/GPU comparison script matches config and input hashes and labels output diagnostic only.
- `run_gpu.cmd xpu` uses native Intel **DD32**, never silently FP32. `run_gpu_fp32_screen.cmd` is the explicitly requested older PyTorch FP32 screening lane. The A084 native DD32 worker is self-contained and built locally; there is no CUDA DD32 execution lane in this package. CUDA FP64 remains available separately.
- `runner.py` now accepts `auto_dt=true`: finds an exact final-time grid and lowers requested `dt` to satisfy an **initial** CFL margin; checks CFL at **every** subsequent step. This addresses both errors observed in v0.1.0. A future CFL increase causes an explicit fail, not silent time-grid drift.

## Technical restrictions

1. **Native DD32 FFT supports power-of-two `N=16,32,64,128,256`. `N=208` WILL NOT WORK on this worker.**
2. `N=16,64,128` with `L=5, core_radius=0.12` are **low-resolution screening**, not resolved core-geometry certification. `N=256,L=4,core=.12` passes the minimal 4 effective spectral cells but is estimated to exceed 20 GiB device memory for this unchanged ~25-buffer implementation; the 16 GB Arc A770 cannot be assumed to fit. Do NOT bypass the memory preflight. The estimate is approximate and based on code buffer counts, not a measured GPU peak.
3. The native 3D SYCL source is a **research worker**, not an attested Framework v1.1.2 A999 worker. The v1.1.2 freeze provides provenance and utilities, not a guarantee for A084 DD32 Euler correctness.
4. The Gaussian core is NOT a physical material core with verified topology; periodized box effects and input smoothness require further study.
5. Actual Intel SYCL compiler/toolchain and device are required. Here **GPU execution was NOT performed**. No CPU fallback exists.
6. No qualified Ruban relative equilibrium, Floquet mode, same-mode mass/stiffness/gyroscopic matrices, or universal Swirl Clock claim is established.

## Windows run instructions

Unpack under:

`C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A084_Trefoil_clock-Mode\A084-v0.1.2`

Open Intel oneAPI developer command prompt and set the existing Python environment. Run:

```bat
python -m pip install -r requirements.txt
run_all.cmd
run_dd32_preflight.cmd
build_dd32_native.cmd --toolchain-check
build_dd32_native.cmd
run_cpu_pair_smoke.cmd
run_dd32_smoke.cmd
```

**Only if both CPU and GPU have really run**, compare identical cases:

```bat
python scripts\compare_native_pair.py ^
  --cpu "..\A084-v0.1.2-outputs\cpu_fp64_pair_n16" ^
  --gpu "..\A084-v0.1.2-outputs\native_intel_dd32_smoke_n16" ^
  --output "..\A084-v0.1.2-outputs\pair_comparison_n16.json"
```

Then (development only) run `run_dd32_n64.cmd`, then a separately planned N128 screen. **Do not submit N256 to A770 until a memory-constrained kernel is demonstrated.**

### CPU qualification with automatic safe timestep (very heavy)

The original error-prone dt schedule is replaced by `configs/qualification_Ruban_n208_L4_auto.json` and a separate `run_cpu_qualification_auto.cmd`. It preserves L=4 and T=1, enforces `dt<=0.0005`, and computes an integer step count from initial CFL. CFL is rechecked at each evolving step.

```bat
set "SST_EULER_GENERATOR_ROOT=C:\...\EulerTrajectoryResolutionGenerator_v0.4.0"
set "SST_A075_SOURCE_ROOT=C:\...\A075-original-source"
run_cpu_qualification_auto.cmd
```

These environment variable roots must contain the actual locally installed source bytes matching the source manifests. Source hash checks will refuse a different version.

### Provenance

The unchanged source files copied from the user-owned A080-v0.3.11 Drive research tree:

- `vendor/a080_native_sycl/a080_native_dd32_euler.cpp` SHA-256 `9d03fc7a8d41ed77bd7553642bb339dddb1e88bce05291777d8716191b5bbfd4`
- `vendor/a080_native_sycl/dd32_math.hpp` SHA-256 `f7dcc99cd289e3d396e8a50510f9dad370a4bab5479e554d53a74e191e7cc2bf`

Build helper `scripts/build_native_sycl_dd32.py` is adapted from the corresponding A080 tool for the A084 installation path; it performs SYCL host-exception canary, GPU probe, and only then writes the local binary and receipt. The full A080 source and framework archives are not copied or modified.

## Evidence hierarchy and next gates

| Gate | State on release | Required to upgrade |
|:--|:--|:--|
| G0 original source | BLOCKED local root | both upstream hash roots verified |
| G1 resolved finite core | BLOCKED | spatial/box/core convergence, material topology |
| G2 conservation | SCREEN only | independent reference/GPU and convergence |
| G3 steady or periodic base | UNRESOLVED | frame-removed equilibrium or periodic orbit |
| G4 isolated intrinsic mode | BLOCKED | eigenvalue / Floquet + long time confirmation |
| G5 coupled background Euler | REFERENCE SCREEN | genuine GPU execution + cross-check |
| G6 same-mode M/K/G | BLOCKED | mode reconstruction and constrained Hessian |
| G7 independent CPU/GPU | BLOCKED | real CPU FP64 and Intel native DD32 matched runs |
| G8 convergence | BLOCKED | time/space/core/box perturbation ladders |
| G9 clock universalization | NOT EVALUATED | two certified material modes |

`run_all.cmd` executes software tests only, never a heavy GPU job. For installation/reporting use sibling `A084-v0.1.2-outputs/`, separate from v0.1.0 outputs.

## References

- B. J. Cantwell, *Elements of Potential Flow*, Stanford AA200 notes, Section 10.9 (2013).
- P. G. Saffman, *Vortex Dynamics*, Cambridge University Press (1992). doi:10.1017/CBO9780511624062.
- T. J. Dekker, *A Floating-Point Technique for Extending the Available Precision*, Numerische Mathematik 18, 224–242 (1971). doi:10.1007/BF01397083.
- A080-v0.3.11 (8 November 2026), user project: unchanged `a080_native_dd32_euler.cpp` and `dd32_math.hpp`; source hashes above.
- Euler Trajectory Generator v0.4.0, `SOURCE_FILE_MANIFEST.json`; Canonical Framework v1.1.2, `FRAMEWORK_CANONICAL_FREEZE.json` (project attestations).

### Optional official framework preflight

If the exact local Euler Generator and A075 source trees are available, run `run_framework_preflight.cmd`. This invokes the unmodified v0.4.0 `framework_preflight.py` after verifying source hashes. It is **technical/source verification only**, not proof of scientific Euler results.

### DD32 memory ladder

```bat
set "PYTHONPATH=%CD%\src"
python scripts\plan_dd32_memory.py
```

`N=208` CPU FP64 is a separate v0.1.2 reference path. The native A080 DD32 FFT cannot execute this non-power-of-two grid. A physically qualified finite-core trefoil on 16 GiB Arc hardware will require a memory-optimized native solver or a different tested decomposition; do not silently reduce the physical box or declare qualification on N=128.

## New v0.1.3 G3/G4 pathway

Start with `README_G3G4_v013.md` and `run_g3g4_plan.cmd`.
This is a DEVELOPMENT extension, not a changed interpretation of earlier v0.1.2 results.
The A080 vendor worker continues to require its declared VRAM; it has not been modified.
