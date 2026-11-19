# A083-v0.1.2 - Diamagnetic Optical Levitation (Framework CMD path fix)

**Status: DEVELOPMENT / synthetic Maxwell-material reference. Not SST validation.**
This is a **new version** fixing the v0.1.1 Windows GPU-environment invocation and isolating non-GPU FREEZE. All physical/numerical models remain unchanged; v0.1.0/v0.1.1 source and outputs stay immutable.

## Installation - Windows 10/11

Extract `A083_v0.1.2_SOURCE.zip` under `SST-Workbench\01_research\A_falsifiers\`. Open a CMD window inside `A083_diamagnetic_optical_levitation\A083-v0.1.2`.

```cmd
install_requirements.cmd
run_a083_reference.cmd
run_a083_cpp_reference.cmd
run_a083_visualizer.cmd
```

The scripts prefer the isolated `.venv`. Alternatively set `SST_PYTHON` to a compatible Python executable. The installer adds NumPy, SciPy, Matplotlib, pytest and ReportLab. The official embedded Framework has its own separate dependency requirements.

## C++ / Visual Studio

The C++17 numerical control requires **MSVC** or **g++/clang++**. The repaired runner searches for `cl.exe`, then uses Visual Studio's `vswhere.exe` and `VsDevCmd.bat`, then checks g++. If you do not have Build Tools, install the **Desktop development with C++** workload and Windows SDK, or run from an **x64 Native Tools Command Prompt for VS 2022**. Compilation and execution evidence is saved to `../A083-v0.1.2-outputs/cpp/CPP_RESULTS.json`.

## Output / PDF visualizer

The standalone PDF script reads `../A083-v0.1.2-outputs/reference/REFERENCE_RESULTS.json` and its generated figures; a missing Framework gate ledger is explicitly shown as `NOT_RUN` instead of causing a failure. An optional real gate ledger can be read from `../A083-v0.1.2-outputs/framework/GATE_LEDGER.json` or the official Framework instance outputs. The PDF is published as `../A083-v0.1.2_PDF_Visualizer_Diagnostic.pdf`. This is a locally generated ReportLab compatibility report, **not** a verified invocation of app_07.

## Official blind Framework runner

Embedded Framework v1.1.2 uses an exact 165-entry runtime SHA-256 inventory. The previous ZIP accidentally omitted three *generic template-only* files. They are restored byte-exact from the official v1.1.2 source archive; the signed runtime is **unchanged**.

For an official Framework FREEZE/FULL with reveal commitment validation, extract **only your own** `A083_v0.1.2_OWNER_PRIVATE.zip` into this family folder, maintaining folder paths. Do not put owner-private files into any public source or blind ZIP.

```cmd
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd FREEZE
run_all.cmd FULL
```

`FULL` may exit with code 3 when the mandatory actual GPU/C++ Framework science backend is absent. An external standalone C++ numerical parity result is not an official Framework G10 hardware certification. Do not claim PASS for GPU based on mocks or CUDA code presence. Do not invoke REVEAL while scientific eligibility is blocked.

## Scope

The synthetic four-cuboid magnetic checkerboard and anisotropic graphite plate are **not measurements**. No laser-control dynamics, full rotational stability, Maxwell-independent SST constitutive closure or independent SST observation is provided. A083 ID remains provisional until checked against the latest local catalog index. Existing A083-v0.1.0 stays immutable.

## Version correction

- Corrected missing runtime template files without changing the signed source manifest.
- Added `requirements.txt`, `install_requirements.cmd`, `run_a083_visualizer.cmd`.
- Added native Windows MSVC detection; native compiler is never faked.
- Corrected PDF gate-ledger path and missing-ledger handling.
- New v0.1.2 protocol commitment is generated independently.

## v0.1.2 changes (Windows runner only)

- `gpu_env_setup.cmd`: uses `"%~dp0."` (ending `\.`) instead of `"%~dp0"` (ending `\`) to avoid the Windows command-line `\"` escape ambiguity that merged `--activation` into `falsifier.toml`.
- `run_all.cmd FREEZE` and `BACKEND_PREFLIGHT`: run under project `.venv`, without automatic GPU-environment creation. Backend probing still reports actual availability and is never GPU-science evidence.
- `run_all.cmd FULL`/`BASIC`/`CERTIFY`: retains fail-closed GPU environment qualification. Set `SST_WORKBENCH_ROOT` if workbench GPU environments are managed there.
- A new version-specific blind commitment and new owner-only key/nonce are generated. v0.1.1 commitments are not reused.
- No Intel SYCL kernel, SST constitutive closure or experimental observations have been added. The external C++ reference remains a CPU numerical diagnostic, not the framework-native pybind backend.

### Windows suggested order

```bat
install_requirements.cmd
run_a083_reference.cmd
run_a083_cpp_reference.cmd
run_a083_visualizer.cmd
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd FREEZE
run_all.cmd FULL
```

If a prior `FULL` is still running, stop it cleanly first. Do not run two framework instances against the same output directory concurrently.
