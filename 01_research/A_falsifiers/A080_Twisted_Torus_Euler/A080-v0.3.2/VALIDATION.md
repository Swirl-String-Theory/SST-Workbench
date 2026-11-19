# A080-v0.3.2 — Rebuild and execution validation

**Date:** 2026-11-06. **Overall scientific status:** UNRESOLVED.

| Check | Observation | Authority |
| --- | --- | --- |
| Fresh instance from user-uploaded Framework v1.1.2 ZIP | Generated with original `tools/new_falsifier.py`; 165 framework files | SOURCE/DEVELOPMENT |
| Original runtime integrity | 165/165 files match embedded `RUNTIME_SNAPSHOT_MANIFEST.json` | PASS |
| Source integrity | All files in `SOURCE_BUNDLE_MANIFEST.json` match | PASS |
| Local tests without compiled extension | 23 passed; four native tests skipped | PASS for executed checks only |
| C++17 compiled in separate Linux validation copy using system compiler and Python/torch-bundled pybind headers | Compiled successfully; no native binary shipped | BUILD_TEST_PASS_LINUX_ONLY |
| Python vs C++ solver tests in Linux validation copy | 27/27 after final test count (C++ parity tests included; see shipped tests) | DEVELOPMENT_NUMERIC_PARITY |
| Official Framework `FREEZE` | Successful in isolated validation copy | PROTOCOL_TEST_PASS |
| Official Framework `BASIC` | Executed C++ seven-twist campaign and emitted blind report and archive; exit 3 due missing second attested backend on this host | DIAGNOSTIC_ONLY |
| Windows batch scripts | Static review and regression tests only; no Windows CMD executed in this environment | NOT_EXECUTED_ON_WINDOWS |
| Actual Intel Arc XPU full Euler GPU science | No Intel Arc device available on build host | NOT_EXECUTED |
| Euler Trajectory Resolution Generator v0.4.0 absolute installation path | Local Workbench path is configured but exact generator install location unknown; executable API not integrated | PATH_DISCOVERY_ONLY |
| Physical conclusions | Spatial/time/core limits, circulation, realized winding, GPU FP32 versus C++ FP64 growth-rate parity not closed | UNRESOLVED |

The Windows command-launcher intentionally does not run `gpu_env_setup.cmd` implicitly. This avoids the v0.3.1 invalid quoted `--activation` path before `FREEZE`. Optional environment setup uses `auto "%~dp0."` (no trailing backslash next to closing quote). The embedded runtime is byte-exact and never patched, even when its automated environment manager differs from expectation.

Stop on failed `verify_selfcontained.py`, failed native C++ compiler/ABI probe, absent torch XPU device, or a failing backend execution receipt. A positive two-backend execution contract does not close scientific gates.
