# A080 v0.1.0 — audited technical smoke, 30 October 2026

**Scientific conclusion: UNRESOLVED. Do not infer stabilizing twist.**

## What ran

- `python -m pytest -q tests`: **6 tests passed**.
- Unforced 3D pseudo-spectral Euler with 7 twist parameter values `-3,-2,-1,0,1,2,3` on `N=16` periodic grid.
- Direct `run_science.py` executed and produced immutable output/ZIP/SHA256.
- `run_campaign.py --mode TEMPORAL --config configs/smoke.json` ran 3 short diagnostic time-step cases. No spatial refinement or full-grid science run.
- The local framework integration installer was **not** run on the user's Windows Workbench or exact source release; it requires a local v1.1.2 RC2 directory and live catalog collision check.

## Quality checks (smoke)

- `box=5`, `core=0.25` (normalized units); core radius covers only `0.8` grid cells: **FAIL scientific core-resolution gate**.
- Minimum measured nonadjacent centerline separation: about `0.308` model units. Since `2*core=0.5`, nominal core regions overlap: **FAIL non-overlap gate**.
- Relative section-circulation ratio across n from about `0.988` to `1.012`: exceeds the prospective 1% cross-n consistency tolerance for extreme n.
- Initial divergence residual `<2e-17` in model units: technical projection check PASS.
- All raw seven growth fits are diagnostic only; differences must not be promoted to physics.

## Next mandatory physical gates

1. Run `FULL` at `N=128, box=3.2, core=0.12` (starting point only; about 4.8 core-radius grid cells).
2. Execute fixed-final-time independent spatial and temporal refinements (`run_campaign.py`), and independent perturbation families.
3. Measure twist after solenoidal projection by tracing actual material vorticity lines; verify cross-sectional circulation matching.
4. Track centerline geometry in a symmetry-reduced reference frame and enforce knot type; the current norm-based paired-trajectory growth by itself is not orbital stability.
5. Implement an independent C++17/pybind11 or GPU 3D Euler science solver, perform precision-qualified full-field parity and satisfy framework 2-of-3.
6. Perform separate box-size and core-profile sensitivity tests, preserve original initial conditions and all source hashes.
7. Only then evaluate whether any `delta_sigma(n) < 0` is large, reproducible and statistically qualified.

**Scope warning:** The p=2,q=3 analytic centerline is geometry input only; E010 v0.4.0 Ruban research geometries are not silently admitted as dynamics evidence.
