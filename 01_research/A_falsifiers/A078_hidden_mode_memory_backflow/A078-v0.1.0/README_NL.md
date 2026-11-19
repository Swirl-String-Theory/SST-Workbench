# A078-v0.1.0 — Hidden-Mode Memory & Energy Backflow

**DEVELOPMENT ONLY / NOT SCIENTIFICALLY CERTIFIED.** Candidate catalog ID A078 is provisional pending the local `catalog_index.json` and `family_hierarchy.json` audit. The project was generated with an instance-local, SHA256-verified **subset reconstructed from the original Framework v1.1.0 Drive source**, including its v1.1.0 executable, hash checking, gates, report compiler, and backend-contract logic. It has **not** undergone upstream full-release equivalence validation.

## What is actually implemented?

- Runnable NumPy FP64 dynamic pilot: two closed coaxial rings in five configurations, zero/one/three fully deformable, closed hairpin-shaped background filaments; finite-core regularized Biot–Savart velocity and midpoint time stepping. **Not a three-dimensional Euler solver.**
- Source-identifiable, static finite-core Biot–Savart kernel in NumPy FP64 and C++17/pybind11, with the Framework's 2-of-3 *actual execution* requirement (C++ only counts if it really compiles and runs).
- Registered gate plan G0–G9, dimensional checks, conserved energy surrogate self/background/interaction split, dimensionless resolution screening, history-confound diagnostic, full sixteen-section scientific LaTeX report and immutable blind outputs.
- Read-only bridge to the real **E010-v0.4.0** atlas via the existing **PKLSA_Universal_Atlas_Adapter_v0.1.0**. It loads an explicitly selected historical trefoil and checks hashes and eligibility. The *analytic ring pilot does not substitute E010 data*. E010-loaded geometry is an INTAKE result only, not an Euler dynamic qualification.

## Installation in SST-Workbench (Windows)

1. Inspect your current catalog to ensure **A078** is unassigned; if occupied, do not overwrite or register this candidate as A078. Preserve the delivered files and resolve the catalog identity first.
2. Extract this ZIP in `C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\`. The archive already contains the correct two-level layout `A078_hidden_mode_memory_backflow\A078-v0.1.0\`, with `FAMILY.yaml` at the family root. Never overwrite an existing A078 family.
3. Use a Python environment with `numpy`, `pytest`, `reportlab`, `pybind11`, and a LaTeX distribution (e.g. MiKTeX/TeX Live) for the full PDF. The recovered runtime's `requirements.txt` lists Python dependencies. For native backend certification use Visual Studio 2022 x64 Build Tools and the correct Python headers and architecture.
4. In a Windows command prompt:

```bat
set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
set "SST_PYTHON=python"
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd ATLAS_VERIFY
python -m pytest -q tests
run_all.cmd BASIC
run_all.cmd FULL
run_all.cmd CERTIFY
```

The protocol is **already frozen**. Do not re-run `FREEZE` after editing code or contracts; a changed scientific protocol requires a new version. If the exact E010 ZIP is in another location, set `E010_ATLAS` to its actual path.

After a run: `python tools\plot_pilot.py` creates a visual diagnostic report from the latest pilot output. `run_all.cmd REPORT_ONLY` creates a unique new copy of the full scientific PDF without modifying archived results.

## Strict scientific gate boundaries

- E010 is *external* and needs a successful local `ATLAS_VERIFY`; this ZIP contains no atlas and copies no E010 geometry.
- The Python local pilot **passes numerical smoke tests only**. The initial ring velocities differ between deformed and undeformed environments, so the observable-state-matched history test remains **UNRESOLVED**; a positive claim requires velocity- and phase-matched ensembles and permutation/held-out validation.
- C++ dynamic Euler integration, actual two scientific backends, spatial and temporal convergence, finite-core limit, three-dimensional Euler dynamics and physical exchange remain unverified. Framework intentionally reports diagnostic output and **exit code 3** if only one backend executes.
- Energy redistribution in the analytic regularized filament model is **not** extracted thermodynamic work, proof of relaxation, an SST Swirl Clock, spin, a photon or self-confinement.
- Output: `hidden_mode_memory_backflow_v0.1.0-outputs/`; unique `<run-id>_BLIND.zip` and `.sha256` plus full scientific PDF are published to the version's parent directory. Private `private/*` reveal materials stay out of blind ZIPs. **Do not publicly redistribute this INSTALLER** because it contains private commitments and keys.

## Source and methodological references

- L. Muruga, F. Ginot, S. A. M. Loos, C. Bechinger, *The extraction of work from hidden degrees of freedom*, Nature Physics (2026), https://doi.org/10.1038/s41567-026-03442-w
- P. G. Saffman, *Vortex Dynamics*, Cambridge University Press (1992), https://doi.org/10.1017/CBO9780511624063
- J. Lin, *Divergence measures based on the Shannon entropy*, IEEE Transactions on Information Theory 37, 145 (1991), https://doi.org/10.1109/18.61115
