# A083-v0.1.1 - Diamagnetic Optical Levitation (Windows repair)

**Status: DEVELOPMENT / synthetic Maxwell-material reference. Not SST validation.**
This is a **new version** fixing the broken v0.1.0 source delivery, without overwriting its historical results.

## Installation - Windows 10/11

Extract `A083_v0.1.1_SOURCE.zip` under `SST-Workbench\01_research\A_falsifiers\`. Open a CMD window inside `A083_diamagnetic_optical_levitation\A083-v0.1.1`.

```cmd
install_requirements.cmd
run_a083_reference.cmd
run_a083_cpp_reference.cmd
run_a083_visualizer.cmd
```

The scripts prefer the isolated `.venv`. Alternatively set `SST_PYTHON` to a compatible Python executable. The installer adds NumPy, SciPy, Matplotlib, pytest and ReportLab. The official embedded Framework has its own separate dependency requirements.

## C++ / Visual Studio

The C++17 numerical control requires **MSVC** or **g++/clang++**. The repaired runner searches for `cl.exe`, then uses Visual Studio's `vswhere.exe` and `VsDevCmd.bat`, then checks g++. If you do not have Build Tools, install the **Desktop development with C++** workload and Windows SDK, or run from an **x64 Native Tools Command Prompt for VS 2022**. Compilation and execution evidence is saved to `../A083-v0.1.1-outputs/cpp/CPP_RESULTS.json`.

## Output / PDF visualizer

The standalone PDF script reads `../A083-v0.1.1-outputs/reference/REFERENCE_RESULTS.json` and its generated figures; a missing Framework gate ledger is explicitly shown as `NOT_RUN` instead of causing a failure. An optional real gate ledger can be read from `../A083-v0.1.1-outputs/framework/GATE_LEDGER.json` or the official Framework instance outputs. The PDF is published as `../A083-v0.1.1_PDF_Visualizer_Diagnostic.pdf`. This is a locally generated ReportLab compatibility report, **not** a verified invocation of app_07.

## Official blind Framework runner

Embedded Framework v1.1.2 uses an exact 165-entry runtime SHA-256 inventory. The previous ZIP accidentally omitted three *generic template-only* files. They are restored byte-exact from the official v1.1.2 source archive; the signed runtime is **unchanged**.

For an official Framework FREEZE/FULL with reveal commitment validation, extract **only your own** `A083_v0.1.1_OWNER_PRIVATE.zip` into this family folder, maintaining folder paths. Do not put owner-private files into any public source or blind ZIP.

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
- New v0.1.1 protocol commitment is generated independently.
