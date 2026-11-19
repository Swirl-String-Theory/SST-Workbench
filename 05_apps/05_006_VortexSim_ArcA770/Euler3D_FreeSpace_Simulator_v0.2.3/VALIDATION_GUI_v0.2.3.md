# v0.2.3 GUI input-resolution repair — validation

## Scope

Only GUI model, desktop dialogs, Vulkan suggestions, configuration metadata, tests and release text updated. Physical Euler kernels `free_euler/free_space.py`, `geometry.py`, `static_energy.py`, and `torch_space.py` are unchanged from v0.2.2.

## Verified

- **47/47** automated tests PASS (original 35 plus 12 new guard/adversarial tests).
- Python compileall PASS.
- Interactive Tk dialog launched under Xvfb virtual display; tested exact screenshot-like `sigma/h=1.12`, yielding valid buttons `N=34` and `sigma=0.3875` for `N=24, box=6, sigma=0.28`.
- One-step actual NumPy CPU Ruban Euler run executed following an explicit manual N-only repair: requested `N=24`, effective `N=34`, `sigma=0.28`, `box=6`. Two `omega` and `velocity` 3D field snapshots saved in NPZ with original and effective configuration recorded in `config.json`, `provenance.json`, `result_ledger.json` and report.
- Every suggestion individually verified against both `CORE_UNDERRESOLVED` and `BOUNDARY_INITIALIZATION_RISK` preflight, N even, N<=96 and original `RunConfig.validate()`; no unverified suggestion is shown.
- Opt-in automatic resolution fix only changes `N`; does not silently alter sigma or box; estimated grid N³ memory increase restricted to <= 4×.

## Limits

- Tk desktop GUI tested under virtual Linux display, not on user's Windows PC.
- Taichi Vulkan/Intel Arc UI runtime NOT_EXECUTED. Vulkan source syntax and repair selection logic checked, but hardware GUI must be validated locally.
- GPU Euler backend NOT_EXECUTED in this release; no GPU science gate promoted.
- No spatial/temporal/core/box convergence or true material-vortex stability certification.
- An automated grid admissibility repair is NOT proof of physical correctness or adequate scientific resolution.
