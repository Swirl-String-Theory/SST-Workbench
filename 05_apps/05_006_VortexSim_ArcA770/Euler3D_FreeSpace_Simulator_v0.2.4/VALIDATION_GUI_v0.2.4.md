# GUI v0.2.4 validation

- **55/55** regression tests pass using `python -m pytest -q tests`.
- Tk desktop smoke run in an Xvfb Linux display: four styled dropdowns, seven numeric spinboxes, live up-arrow action (`N: 80 → 96`), preset selection without implicit changes, explicit Apply and manual override.
- Dropdowns legible with dark field and white text in the virtual desktop screenshot.
- Euler kernels and source-provider code are byte-identical to v0.2.3.
- **Not executed**: Windows native display, Intel Arc GPU, CUDA, or scientific grid convergence in this GUI-only patch.
- Existing GUI memory cap `N≤96` is unchanged. Increasing this is a separate performance/safety change.
- See `VALIDATION_GUI_v0.2.4.json` for machine-readable evidence.
