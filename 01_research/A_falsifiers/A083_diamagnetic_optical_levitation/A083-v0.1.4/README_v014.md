# A083-v0.1.4 — Correct scientific gate sequencing and Intel standalone runner

Preserves the complete v0.1.3 magnetostatics and native scientific kernels, with byte-exact Framework 1.1.2.
The v0.1.3 frozen files and output reports are not modified.

## Gate order

1. G0, G1, G2, G3, G8 are registered without calling `ledger.run_evaluators`.
2. A real, verified `GATE_PRECHECK` matrix is computed using Framework `run_auto_matrix`; G5 and G6 compare **actually executed** C++/Intel native science to Python FP64. No probe-only PASS.
3. Framework executes an **independent second** official backend matrix, and then assesses G10 using `assess_numeric_control`. G10 was deliberately left unrecorded until this point.
4. Framework fills the remaining disabled/deferred gates and writes the immutable ledger and blind archive.

The two executed matrices intentionally repeat small native numerical workloads, avoiding changes to the embedded canonical Framework runner. G5/G6 and G10 are not empirical SST gates.

## Commands (Windows)

Extract SOURCE and OWNER_PRIVATE ZIPs into `01_research\A_falsifiers\`, preserving the folder layout.

```bat
install_requirements.cmd
run_a083_reference.cmd
run_a083_cpp_reference.cmd
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd FREEZE
run_all.cmd FULL
run_a083_intel_arc.cmd
run_a083_visualizer.cmd
```

The standalone Intel runner now puts `_sst_runtime` first in `PYTHONPATH`, so it can locate `sst_falsifier` without separate manual setup. It does **not** modify the frozen Framework.

## Certification boundaries

- Only actual Intel Arc SYCL/DD32 hardware execution may qualify G6.
- G10 requires Python plus at least one verified second implementation and numerical parity below preregistered tolerances.
- G3 experimental data and G8 independent SST constitutive closure remain UNRESOLVED.
- The synthetic levitation height remains 0.542294953 mm for the fixed test configuration, not an experimentally measured quantity.
- Linux/no-GPU smoke: G6 UNRESOLVED, G10 may PASS if genuine C++ and Python implementations execute and compare. This is still CPU-only; to assert two **distinct lanes** (CPU+GPU) require G6 PASS.
