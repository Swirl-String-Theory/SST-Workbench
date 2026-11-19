# A080-v0.3.6 — Fixed-Time Growth Fit / C++ FP64 + Intel DD32 + CUDA FP64

**Scientific status: DEVELOPMENT / UNRESOLVED.**

This is a **new, create-only** instance derived from the original v0.3.2 standalone Framework instance, originally constructed using `tools/new_falsifier.py` from the **user-uploaded** `SST_Falsifier_Framework_v1.1.2-CANONICAL_FROZEN(1).zip`. It does NOT depend on an installed/remote Framework, and does NOT patch any prior version. All 165 framework runtime files stay byte-identical to the generated snapshot. The uploaded source ZIP's *internal* release metadata is still `RC2_AWAITING_SAME_BYTES_WINDOWS_HARDWARE_ACCEPTANCE` / `canonical_frozen=false`; do not report that internal release as certified or frozen based on the archive's filename.

## Installation without replacing prior versions

Extract **only the new** `A080-v0.3.6/` directory into your existing family directory:

```text
C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\
    A080-v0.3.0/      (unchanged)
    A080-v0.3.1/      (unchanged; may be broken)
    A080-v0.3.6/      (NEW)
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
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\A080-v0.3.6
python -m pip install -r requirements_a080.txt
python -m pip install pybind11 reportlab pytest
python verify_selfcontained.py
python -m pytest -q tests_a080
run_all.cmd EULER_CHECK
run_all.cmd EULER_API_CHECK
run_all.cmd FREEZE
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd BASIC
run_all.cmd FULL
```

`EULER_CHECK` returns success for either a fully source-verified local v0.4.0 installation or the bundled manifest-verified generator reference subset. It is a source-provenance check, not a numerical solver run. You may continue a **diagnostic standalone analytic seed** run if the generator is not present, but such a run does NOT meet the separately requested Euler Generator v0.4.0 integration requirement.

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
- Resolver: `verify_euler_generator.py`, also callable as `run_all.cmd EULER_CHECK`; API check: `run_all.cmd EULER_API_CHECK`

The **exact absolute path has been provided**; therefore no imaginary path is hard-coded. The resolver recursively discovers a uniquely named directory within the known Workbench root. It rejects ambiguous locations, mismatched names, absent directories and empty source folders. When the generator lives outside the Workbench root:

```bat
set "SST_EULER_GENERATOR=D:\YOUR_ACTUAL_LOCATION\EulerTrajectoryResolutionGenerator_v0.4.0"
run_all.cmd EULER_CHECK
```

For the installed v0.4.0 source, `EULER_CHECK` validates all 208 SHA-256 source files and reports `SOURCE_MANIFEST_QUALIFIED`. With no local generator, it also validates an embedded 3-file resolver subset. `EULER_API_CHECK` actually invokes `resolver.run.rk4_shared` to compare a one-step A080 reference Euler field and tracer integration. **A080 v0.3.6 still uses its separately implemented analytic Ruban T(2,3) seed, b=77/500**, and the generator v0.4.0 uses the generator v0.4.0 shared RK4 routine for an independent short reference API test, but **does not** use the v0.4.0 A075/A077 provider machinery for production A080 fields. FULL remains C++/GPU and source-provenance-qualified separately. This is stated explicitly rather than silently passing a research gate.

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

## New v0.3.6: actual Euler Generator v0.4.0 API diagnostic

- Original source code (`resolver/run.py`, `resolver/adapters.py`, `resolver/__init__.py`) is copied byte-exact from the uploaded v0.4.0 generator. The full 208-file external manifest is checked when available.
- `run_all.cmd EULER_API_CHECK` runs the **actual original** `rk4_shared` with an A080-specific adapter implementing `rhs`, `proj`, `interp`. The same Euler field is advanced independently using A080 `EulerFFT.step`; a relative Fourier-state error threshold of `2e-11` is pre-registered. Three tracer paths advance with the generator routine.
- The G1 technical source gate executes this low-resolution reference check. It does not imply that the generator supplies the Ruban initial conditions for C++ and GPU FULL; the stock generator adapters only support A075 and A077.
- The previous v0.3.2 remains frozen and untouched. Run any new v0.3.6 `FREEZE` only after the current v0.3.2 FULL has completed.


## v0.3.6 supplementary accelerator precision upgrade (RESEARCH TRACK)

**The Framework v1.1.2 embedded runtime is identical and untouched.** Its native
`sycl_worker.cpp`/`cuda_dd32.cu` remains a Biot--Savart operator implementation,
**not a complete Euler FFT/RK4 implementation**. Framework backend identity
rules require native worker binary attestation for a `dd32` / `float64`
precision policy. Accordingly, v0.3.6 does **not** falsely substitute PyTorch
for these native workers or represent these new research runs as full Framework
G6 certification. Existing `run_all.cmd FULL` continues to run C++ FP64 +
Intel torch FP32 as in v0.3.3. Two additional actual Euler device solvers are
provided for properly labeled independent numerical campaigns:

| Command | Hardware | Full Euler precision | Status |
|---|---|---|---|
| `run_all.cmd GPU_DD32 --preflight-only` | Intel Arc A770 | binary32x2, explicit radix-2 FFT/projection/RK4 | DEVICE ONLY |
| `run_all.cmd GPU_DD32` | Intel XPU | double-single (DD32), compensated FFT including all butterflies | RESEARCH GPU, not native-worker-certified |
| `run_all.cmd GPU_CUDA_FP64 --preflight-only` | GTX 1060 6GB (sm_61) | device IEEE FP64/complex128 FFT probe | DEVICE ONLY |
| `run_all.cmd GPU_CUDA_FP64` | NVIDIA CUDA | full field IEEE FP64/complex128 FFT/projection/RK4 | RESEARCH GPU, not native-worker-certified |

On Intel, `experiment/dd32_torch.py` implements a **new** double-single FFT with
hi/lo components for both real and imaginary data, projection, nonlinear Euler
operator and RK4. This is **not just a float32 FFT relabeled DD32** and does
not call `torch.fft` for the Intel research lane. It uses binary32 arithmetic
and constant coefficients split on CPU before upload. Statistical time step
selection and final scalar diagnostics use reduced accuracy and must be audited.
The Python/Torch XPU implementation has not been run on actual Arc hardware in
this build; hardware performance, kernel support and any parity claims are open.

### Start with short numerical probes, not a N=128 FULL

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\A080-v0.3.6
python verify_selfcontained.py
run_all.cmd EULER_CHECK
run_all.cmd EULER_API_CHECK
run_gpu_dd32.cmd --preflight-only
run_gpu_dd32.cmd --N 16 --n-values 0,+2 --t-end 0.035
```

**NVIDIA GTX 1060 6GB**: maintain a **separate CUDA Python environment**;
install the CUDA 12.6 PyTorch build for Pascal/SM61, not a default CUDA 13
wheel. Install the CUDA Toolkit 12.6 if invoking native CUDA worker builds;
PyTorch's CUDA wheel itself supplies the needed CUDA runtime libraries.

```bat
setup_cuda_pascal.cmd
run_gpu_cuda_fp64.cmd --preflight-only
run_gpu_cuda_fp64.cmd --N 16 --n-values 0,+2 --t-end 0.035
```

The defaults are deliberately cheap. Select `--N 32` and `--N 64` only after
short runs and check memory. At N>32 for DD32 and N>64 for GTX 1060, the
launcher demands `--allow-expensive`; this is a safety guard, not a convergence
qualification. A new time-stamped output folder, `cases/n_*.json`, an unblinded
`*_DIAGNOSTIC.zip` and matching SHA256 are generated independently for each
command. Completed twist cases are preserved on failures. The scripts never
fetch remote Framework/template code or modify old releases.

**GPU status in this source release:** hardware execution NOT_RUN on the build
host. `GPU_DD32` is a PyTorch XPU implementation, NOT the embedded framework's
native SYCL worker; `GPU_CUDA_FP64` uses native-device FP64 in PyTorch/CUDA,
NOT the framework's separate native CUDA worker. If the actual device is absent,
the commands fail closed. For formal Framework DD32/FP64 G6 certification, a
separate version must implement the *entire* Euler science in the attested native
workers (rather than their existing Biot--Savart operator alone).

**Hardware capacity:** the GTX 1060's device has genuine FP64 but slow FP64
throughput and only 6GB video memory. It is appropriate for small-grid
independent numerical checks, not automatically for a 128^3 seven-twist
production campaign. Profile and compare one Euler step before increasing N.

### Native Framework worker controls (Biot--Savart only)

`run_all.cmd FRAMEWORK_DD32_CHECK` executes the **original embedded** native
Intel SYCL double-single Biot--Savart worker and records an on-device
arithmetic comparison. `run_all.cmd FRAMEWORK_CUDA_FP64_CHECK` does the same
using the original native CUDA FP64 Biot--Savart worker. These commands do
**not** solve the full Euler system and cannot qualify A080's Euler G6 gate.
They are optional hardware acceptance controls that ground which arithmetic
operators are already available in Framework v1.1.2.

## v0.3.6 CUDA FP64 runner correction (2026-11-06)

Version v0.3.4 contained a runtime AttributeError in `experiment/gpu_precision_lanes.py`:
`_run_case_cuda` accessed `s.t`, while `TorchEuler` exposes the injected
PyTorch module as `s.torch`. All four accesses now use `s.torch`.
Regression tests exercise paired n=0 and n=+2 FP64 Euler trajectories on CPU
**solely as a mathematical smoke test**; this is not GPU hardware evidence.
`run_gpu_cuda_fp64.cmd` still refuses CPU fallback.

Upgrade is create-only: extract the new `A080-v0.3.6` folder alongside
`A080-v0.3.4`. No files under `_sst_runtime` were changed. The GPU precision
lanes remain research diagnostics outside the framework native-worker
attestation; passing them does not certify the proposed twist stability.


## v0.3.6 — fixed physical-time growth measurement (CORRECTED)

Earlier v0.3.5 fit slopes depend on the adaptive integration-step output
timestamps, an observable-sampling confounder for time-refinement tests.
The new `experiment/growth_fit.py` defines `A080-GROWTH-FIT-2`, with 12 fixed
physical observation times in [0.25T, 0.80T], from logarithmic distance
interpolation. It requires >=6 **actually computed** distances in the fitting
window and maximum bracketing gap <=0.15T; otherwise `fit.sigma` is null
and `fit.status=UNQUALIFIED`. The interpolated points are correlated and do
not constitute 12 independent Euler measurements. The original step-dependent
fit is retained **only** under `fit.legacy_step_fit`; sparse candidate slopes
are explicitly nonqualified. All full runs and both accelerator research lanes
use the same fitting contract. C++ kernel and bundled Framework are unchanged.

For new 10-step comparable GPU runs, use:

```bat
run_gpu_cuda_fp64.cmd --N 32 --n-values 0,+2 --t-end 0.035 --dt-max 0.0035
run_gpu_dd32.cmd --N 32 --n-values 0,+2 --t-end 0.035 --dt-max 0.0035
```

Then halve the time step to 0.00175 in each command for an actual two-level
temporal comparison on the same 12 observation times. Do not interpret N=32
vs N=64 as pure spatial convergence: the launcher still changes box/core/etc
when N>32 (separate future issue). For retrospective, read-only reanalysis:

```bat
python reanalyse_growth_archives.py --archive path\to\old_outputs_DIAGNOSTIC.zip
```

This creates a new versioned analysis output folder + archive; original
ZIPs, source data, and previous preregistrations stay untouched.
