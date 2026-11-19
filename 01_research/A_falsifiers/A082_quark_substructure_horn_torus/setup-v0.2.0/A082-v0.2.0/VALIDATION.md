# A082 v0.2.0 - Validation and evidence ceilings

- Framework: embedded source-locked 1.1.2 runtime. `framework_bootstrap.py` recomputes source hashes at every entrypoint.
- Local tests: `python -m pytest -q tests`. Mathematical GPU RHS parity on *torch CPU* in a test is not counted as an executed GPU backend.
- Actual GPU path: `run_gpu.cmd --a075-root ... --gpu-device cuda` on real NVIDIA GPU with native FP64/complex128 FFT or `--gpu-device xpu` when Intel hardware supports the same. No fallback. Real Euler solver and final state/marker parity must execute for G5/G6 numeric eligibility.
- For actual finite-core source pin: check `A075 experiment/euler3d.py=e66cb8430d70e2738f6ddb2505d446c47b2a11cb71d9f6310ebbb2321748a063` and `experiment/ruban.py=6c402e8f9928556f3593447ef85f7874d23f472f21d689261a30bafa623642f6` and verify the primary Ruban seed. Other A075 versions are not interchangeable.
- Spatial ladder: N=16/24/32 smoke, N=32/48/64 pilot, N=390/468/546 qualification; separately check memory and physical time. Internal `small_radius=77/500`; `N_min=390` at L=10, four retained spectral points per small radius.
- Temporal ladder: dt, dt/2, dt/4 for identical numerical time end, not identical frame count.
- Failures stop scientific promotion; pilot/refinement ratios and passive-marker diagnostics never establish a material tube.
- `run_instance.py BASIC` remains BLOCKED under the official canonical Framework 2-of-3 native science contract until proper native full-field Euler workers are provided; a PyTorch tensor implementation used in the standalone gate is **not** a drop-in Framework native worker.
- G7 continuity: conserved imposed passive scalar only. The full physical quark current and collider form factor are missing.
- Never mark a backend not executed here as PASS, even if prior A075 or A999 reports mention that hardware.

## Actual build-host release acceptance (2026-11-07)

- A new source archive was extracted and its 79 inventoried version-source files rehashed successfully; **18/18 pytest tests PASS** in the extracted source, including CPU-only mathematical RHS parity for the independent torch Euler implementation.
- Local regular run `python run_all.py --gpu auto` completed and generated real report, ledger and output ZIP; G0/G1/G2 PASS, G3 FAIL, G4/G5/G6 NOT_RUN_PREREQUISITE, G7/G8 UNRESOLVED.
- GPU-required mode returned exit code **3** on this build host without the pinned source / accelerator, as required (not counted as GPU execution).
- Framework `initialize_local_private.py` + `run_instance.py FREEZE` returned exit **0** on an isolated test copy. `run_instance.py BASIC` returned exit **3** after generating its report and archive: scientific 2-of-3 backend execution unfulfilled. No FULL or CERTIFY qualification performed.
- The original local private reveal keys/nonce were **excluded** from the source and BLIND archives.
