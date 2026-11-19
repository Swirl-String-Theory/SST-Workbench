# A080-v0.3.1 — Native C++ / Intel XPU GPU Euler Twist Falsifier (self-contained)

**Status: UNRESOLVED / DEVELOPMENT.** This version patches v0.3.0 without changing its frozen files, output roots, or existing hashes.

## Answer: is this made with the SST Falsifier Framework?

Yes. The unmodified `_sst_runtime/` is embedded from the exact user-uploaded `SST_Falsifier_Framework_v1.1.2-CANONICAL_FROZEN(1).zip`. Its own SHA-256 manifest is checked at each bootstrap; no external Workbench framework, Google Drive, E010 or installed SSTcore package is loaded. The uploaded ZIP's *internal* release still claims RC2 (not canonical frozen), preserved as source evidence.

## Computational architecture

- **C++17 / native pybind11**: `native/cpp/native.cpp` contains the entire 3-D periodic Fourier-Galerkin Euler scientific solver, analytical Ruban T(2,3) seed with b=77/500, finite-core vorticity pitch, approximate nearest-branch geometry, balanced spatial regularity, Helmholtz projection, native radix-2 FFT and RK4 integration. Full native CPP `double` precision; no FP32 fallback.
- **Python**: framework runner and JSON/PDF/ZIP orchestration, final tiny log-slope regression. No CPU Python fluid time integration in BASIC/FULL by default. GPU trajectory evolution uses PyTorch kernels; CPU Python is used to construct the GPU initial fields.
- `experiment/euler_twist.py` is **retained only as an optional short independent Python reference**, activated in BASIC by environment variable `A080_BASIC_PYTHON_PARITY=1`. This reference does not run for FULL/CERTIFY.
- Native module built by the **embedded framework** `BACKEND_PREFLIGHT`; its real `.pyd` (or `.so`) hash is recorded in the executed backend evidence. Generic Biot-Savart preflight never counts as science.
- **Real GPU science:** `experiment/euler_gpu.py` evolves all seven paired 3D Euler trajectories using PyTorch XPU (`torch.fft.fftn`, spectral Leray projection, RK4) on Intel Arc. The analytic geometry/initial field is constructed on CPU, then copied to the GPU; GPU execution is attested via the actual XPU device and per-case receipts. Provider `cuda` is selectable before FREEZE for NVIDIA torch CUDA FP32. **This lane is explicitly float32 / SCREENING_ONLY, NOT DD32, and not CUDA native FP64.** No silent precision downgrade or CPU fallback. FULL runs native C++ FP64 and actual GPU FP32; the framework counts true execution of 2 categories only when both are attested. Physical scientific gates remain UNRESOLVED even with 2-of-3 execution.

## Installation (Windows, no external template)

Extract ZIP into `C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\`. The archive contains `A080_twisted_torus_euler_growth/A080-v0.3.1` and `FAMILY.yaml`. Catalog ID `A080` remains provisional; check your live index, do not overwrite a conflicting family. Preserve previous A080 version directories.

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_twisted_torus_euler_growth\A080-v0.3.1
python -m pip install -r requirements_a080.txt
python -m pip install pybind11 reportlab pytest
python verify_selfcontained.py
run_all.cmd BACKEND_PREFLIGHT
python -m pytest -q tests_a080
run_all.cmd FREEZE
run_all.cmd BASIC
run_all.cmd FULL
run_all.cmd CERTIFY
```

`run_all.cmd BACKEND_PREFLIGHT` must succeed with a C++17 compiler (MSVC 2022 on Windows) and `native_ext/_sst_native*.pyd`. If it cannot build, **STOP**. Python will not take over the Euler solver. On Windows native builds require locally installed MSVC and Windows SDK in addition to Python packages; these are build prerequisites, not external Framework dependencies.

Optional short backend parity (BASIC only, N=16):

```bat
set "A080_BASIC_PYTHON_PARITY=1"
run_all.cmd BASIC
set "A080_BASIC_PYTHON_PARITY=" 
```

For direct native-only diagnostics:

```bat
python run_science.py --config configs/smoke.json --label cpp_smoke --output-parent ..
python run_science.py --config configs/full_protocol.json --label cpp_full --output-parent ..
```

Both scripts call C++/pybind11. A native log records actual progress every 10 Euler timesteps by integer twist `n`; if a run is interrupted, completed n-cases are stored in the new run output under `backend_science/cpp_cases/n_*.json` or direct `cpp_cases/n_*.json`. **Automatic resume is NOT implemented**; these are partial audit results only.

## Scientific scope and limits

- 7 twists `n=-3,-2,-1,0,1,2,3`; `n` is imposed pitch input, not certified integer winding after the Fourier projection.
- For matching initial seeds, a paired reference/perturbed 3D Euler trajectory yields a finite-time log-distance slope. This is **not** a Lyapunov/Floquet spectrum, knot-stability theorem or SST particle evidence.
- C++ and GPU FFT support **only power-of-two grid sizes** `N>=8`. Spatial screening levels are `64,128,256`; all tests keep dimensionless final time fixed. `N=64` may underresolve the core. Heavy `N=256` may need substantial memory/time.
- Full `N=128` is a long simulation even in C++; its full cost cannot be inferred from a tiny `N=16` parity test. Plan for memory, workload and run time without claiming universal speedups.
- **Circulation matching, realized vorticity winding, topology evolution, box-size convergence, core-size convergence, held-out perturbations and FULL multi-backend parity remain UNRESOLVED.** Any diagnostic best twist is only a screening number.
- No automatic FREEZE in source ZIP. FREEZE binds scientific protocol text and should run once when the local study is ready; do not modify source after freezing, otherwise prepare another version.
- `private/` contains **private research keys** embedded by the original framework instance generator. Never publish this internal personal ZIP or its private directory publicly; the archive is intended for personal use only.

## Native validation criteria

`tests_a080/test_cpp_native.py` compares all seven C++ and Python `N=16` results to a numerical tolerance for energy, helicity and finite-time growth. It requires a native module generated by BACKEND_PREFLIGHT and never substitutes Python when native code is missing. `SOURCE_BUNDLE_MANIFEST.json` and `RUNTIME_SNAPSHOT_MANIFEST.json` validate sources separately. No Google Drive access is required.

## GPU precision and execution v0.3.1

On Intel Arc, `falsifier.toml` pins `[gpu] provider="intel", precision="float32"` **before FREEZE**, to route the embedded framework through its real `torch_xpu` GPU science admission. Native Intel `dd32-fp32x2` remains a separate framework precision pathway and is **not** implemented for this Euler experiment. Using `precision="auto"` resolves to native DD32 and causes this research GPU backend to fail closed rather than misreporting FP32 as DD32.

The GPU kernel has no CPU fallback; GPU device type, `torch.__version__`, FFT proof, mode, input SHA-256, and seven actual GPU trajectories are persisted into `backend_science/gpu.json`. The framework verifies backend identity and evidence hash. At present the generic framework 2-of-3 count is **execution admission only**, and supplies **no physics certification** or precision-equivalence claim. Intel FP32 can lose small-perturbation accuracy at epsilon=1e-5: do not interpret sigma parity as physics without independently measured rounding error and convergence.

For Windows GPU environments, use the embedded `gpu_env_setup.cmd` if PyTorch XPU is missing. Because the local C++ `pybind11` module is Python ABI-specific, run `BACKEND_PREFLIGHT` in the same Python environment as the GPU runner. The standalone launcher can bootstrap a GPU Python environment; verify compiler availability before FREEZE. If the GPU is absent, reports remain blocked, no CPU surrogate.

The GPU *numerical operator* is unit tested separately on CPU in float64, but CPU tests are never claimed as actual XPU execution. **Windows Intel Arc XPU science still requires an on-device run and evidence validation.**
