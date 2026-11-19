# A080-v0.3.2 — Self-contained C++ / Intel GPU Euler Twist Falsifier

**Scientific status: DEVELOPMENT / UNRESOLVED.**

This is a **new, create-only** version constructed with `tools/new_falsifier.py` from the **user-uploaded** `SST_Falsifier_Framework_v1.1.2-CANONICAL_FROZEN(1).zip`. It does NOT depend on an installed/remote framework, and does NOT patch `A080-v0.3.1`. All 165 framework runtime files stay byte-identical to the generated snapshot. The uploaded source ZIP's *internal* release metadata is still `RC2_AWAITING_SAME_BYTES_WINDOWS_HARDWARE_ACCEPTANCE` / `canonical_frozen=false`; do not report that internal release as certified or frozen based on the archive's filename.

## Installation without replacing previous versions

Extract **only the new** `A080-v0.3.2/` directory into your existing family directory:

```text
C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\
    A080-v0.3.0/      (unchanged)
    A080-v0.3.1/      (unchanged; may be broken)
    A080-v0.3.2/      (NEW)
        _sst_runtime/
        native/cpp/native.cpp
        experiment/euler_gpu.py
        run_all.cmd
        verify_euler_generator.py
        ...
```

Use a fresh Python virtual environment with the dependencies listed in `requirements_a080.txt`, plus `pybind11` and an accelerator-specific **PyTorch build with functional XPU or CUDA support**. The Framework is embedded, **third-party Python packages and device drivers are not bundled**. Keep Python ABI consistent across the native C++ build and GPU run.

### Windows run order

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\A080-v0.3.2
python -m pip install -r requirements_a080.txt
python -m pip install pybind11 reportlab pytest
python verify_selfcontained.py
python -m pytest -q tests_a080
run_all.cmd EULER_CHECK
run_all.cmd FREEZE
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd BASIC
run_all.cmd FULL
```

`EULER_CHECK` returns 4 when the independent local generator installation is not found. It is **not** an Euler numerical solver run; it is a path-provenance check. You may continue a **diagnostic standalone analytic seed** run if the generator is not present, but such a run does NOT meet the separately requested Euler Generator v0.4.0 integration requirement.

`FREEZE` does **not** install or bootstrap GPU packages. Unlike the broken v0.3.1 startup, `run_all.cmd` does not pass a quoted `%~dp0` argument to the GPU environment bootstrap. For optional GPU environment setup **before running `BACKEND_PREFLIGHT`**, call:

```bat
call gpu_env_setup.cmd
```

This optional script passes a canonical path ending in `\.` to the original embedded GPU setup manager; after it finishes, use the same terminal so the selected `SST_PYTHON` is respected. Alternatively, activate a pre-existing virtual environment containing a verified PyTorch XPU build. If your environment cannot execute actual `torch.fft.fftn` on `xpu:0`, the GPU backend is **NOT_EXECUTED**. No CPU fallback is allowed.

### Euler Trajectory Resolution Generator v0.4.0 location

Preconfigured in `configs/euler_generator_v0.4.0.json`:

- Known Workbench root: `C:\workspace\projects\SST-Workbench`
- Required product/version folder name: `EulerTrajectoryResolutionGenerator_v0.4.0`
- Optional full-path override: environment variable `SST_EULER_GENERATOR`
- Resolver: `verify_euler_generator.py`, also callable as `run_all.cmd EULER_CHECK`

The **exact absolute path was not provided**; therefore no imaginary path is hard-coded. The resolver recursively discovers a uniquely named directory within the known Workbench root. It rejects ambiguous locations, mismatched names, absent directories and empty source folders. When the generator lives outside the Workbench root:

```bat
set "SST_EULER_GENERATOR=D:\YOUR_ACTUAL_LOCATION\EulerTrajectoryResolutionGenerator_v0.4.0"
run_all.cmd EULER_CHECK
```

The `FOUND_PATH_ONLY` verdict identifies a local source location and provenance hashes of available top-level files. It does **not** prove API compatibility or mean that the Euler generator is called. **A080 v0.3.2 still uses its separately implemented analytic Ruban T(2,3) seed, b=77/500**, and the generator v0.4.0 has **NOT** been integrated into the numerical initial-value calculation because its installed API/source was not supplied. This is stated explicitly rather than silently passing a research gate.

## Scientific backends and authority

- **C++17 / pybind11 binary64:** real, self-contained, periodic Fourier-Galerkin incompressible Euler, native radix-2 FFT, projected finite-core vorticity, paired trajectories and RK4 integration for all `n=-3..3`. Compiled on the user's machine by `BACKEND_PREFLIGHT`; retain the compiled binary fingerprint. No fallback to Python for `FULL`.
- **Intel Arc XPU `torch.float32` / `complex64`:** the distinct `experiment/euler_gpu.py` full-field Euler solver performs Fourier projection and RK4 on `xpu:0`. `cuda:0` can be selected *before FREEZE* but this version uses FP32 on both providers. Accelerator execution needs actual on-device evidence (`backend_science/gpu.json`). **This is SCREENING_ONLY, not DD32/FP64**, and may have substantial error in small-perturbation growth rates.
- **Python NumPy FP64:** retained as an optional `BASIC` reference, enabled with `set "A080_BASIC_PYTHON_PARITY=1"`; it is disabled in `FULL`.

The Framework's 2-of-3 execution count means only that two distinct implementation categories ran. It is **not** a fluid-dynamics, precision-equivalence or knot-stability certification. C++/GPU growth-rate parity, spatial/temporal/core convergence, circulation matching, realized post-projection winding and knot topology remain unqualified.

## Reproducibility and outputs

- `run_all.cmd FREEZE` binds the preregistered science/source/gate/report contracts. **Do this once after inspecting settings; do not edit source afterwards.** A clean source ZIP is intentionally unfrozen.
- `run_all.cmd BASIC` uses `configs/smoke.json`; its grid is knowingly underresolved and its outcomes are not physics evidence.
- `run_all.cmd FULL` uses `configs/full_protocol.json` (N=128, seven twists) and can be very expensive. Independent GPU and C++ science kernels are required; the GPU precision gate cannot promote FP32 automatically.
- Framework runs write uniquely named report PDFs, blind ZIPs and machine-readable ledgers. C++ and GPU kernels preserve completed twist-case files when enabled; these are not automatic restarts.
- `python verify_selfcontained.py` verifies embedded runtime SHA-256 + local scientific source hashes. It must PASS **before** FREEZE. A missing source is a fail, never silently repaired by fetching from a network.

## Known limits

The integer `n` prescribes the initial raw vorticity pitch; Fourier projection may change realized field-line winding. The estimated `sigma` is a finite-time paired-trajectory growth slope, **not** a Floquet multiplier or nonlinear orbital-stability theorem. The analytic Ruban geometry may self-overlap for some core radii, so no stable-knot claim follows from the screening plot. The user-uploaded Framework runtime currently calls itself RC2 internally, despite the archive filename.

Private preregistration keys under `private/` are included for the user's local use; **do not publish the full source ZIP as a public blind artifact**.
