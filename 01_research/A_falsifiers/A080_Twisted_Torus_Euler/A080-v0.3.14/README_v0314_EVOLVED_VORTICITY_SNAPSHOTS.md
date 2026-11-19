# A080-v0.3.14 — WG14 actual Euler-evolved vorticity snapshots

**Scientific status: UNRESOLVED.** This is a separate, post-sweep exploratory new version. Original A080-v0.3.13 and historical GPU outputs remain intact. The Canonical Framework v1.1.2 runtime and the bundled Euler Trajectory Generator v0.4.0 one-step reference bridge are unchanged. The latter is **not** the GPU's full Euler trajectory generator.

## New capability and exact definitions

The native C++17/Intel oneAPI-SYCL DD32 solver now accepts `--snapshot-times` and `--snapshot-dir`. After truly integrating the **unperturbed** reference spectral Euler velocity state on Intel Arc, it performs an inverse GPU DD32 Fourier transform and exports the real physical-space velocity `u_n(x,t)` at exactly requested times. The paired perturbed state is *not* exported. The Python postprocessor calculates `curl(u_n)` spectrally from these **actual evolved snapshots** and optionally traces their field lines with the existing WG13 interpolation and RK4 scheme. It does not integrate the Euler partial differential equation on the host.

- Defaults **unchanged**: no snapshots unless `--snapshot-times` is supplied.
- **Times must be strictly ascending** and within `[0, t_end]`; no interpolation; the native RK4 time increment is clipped at every requested instant. Snapshot-enabled runs can have different partitions from older campaigns, so do **not** compare their growth results without checking the actual RK4 observation/step schedule.
- Snapshots are raw **little-endian IEEE-754 binary64 host storage** of GPU-DD32 results. Storage as double does not imply independent GPU FP64 arithmetic. Layout `[component][x][y][z]`, shape `(3,N,N,N)`, z fastest. Three components are `ux, uy, uz`. A N=128 snapshot is 48 MiB, and a seven-case, three-time sweep needs at least 1008 MiB of raw snapshots.
- Each file is written via a `.partial` file then renamed, and SHA-256 plus bytes, time, RK4 step, backend binary/source identifiers and the maximum residual inverse-FFT imaginary magnitude are recorded. The host verifies that every intended file exists and that `t=0` exported velocity agrees with the independently reconstructed projected initial seed within tolerance.
- **Storage contract:** the main `-outputs_DIAGNOSTIC.zip` contains `SNAPSHOT_MANIFEST.json`, `GPU_EXECUTION.json`, per-case files and `REPORT.pdf`, but does **not** contain large `.bin` files. The latter are kept in a sibling `...-snapshots/` directory. Use `--bundle-snapshots` if you want an additional independently SHA-256-verified `...-SNAPSHOTS.zip` with the raw data; preserve it with the main report. Neither archive is automatically a certified Framework result.
- If any expected snapshot is missing, wrong-sized, non-finite, or hash-mismatched, the run fails closed with `FAILURE.json` and cannot claim a successful WG14 result.

## Run on Intel Arc A770 (first: cheap pilot)

From the extracted version directory, in a Windows **Intel oneAPI** command prompt:

```bat
python verify_selfcontained.py
python -m pytest -q tests_a080
run_all.cmd FREEZE
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat"
build_native_dd32.cmd

run_gpu_dd32_native.cmd --N 32 --n-values 0,+1 --t-end 0.14 --dt-max 0.000875 --box 3.2 --core 0.12 --epsilon 0.00001 --samples 512 --snapshot-times 0,0.035,0.14 --bundle-snapshots
```

The N=32 pilot checks the data path only; core resolution is insufficient for any topology or stability claim. Subsequently run a **relevant N=64** campaign, and compare results across N=64 and N=128 with matched parameters:

```bat
run_gpu_dd32_native.cmd --N 64 --n-values 0,-1,+1 --t-end 0.14 --dt-max 0.000875 --box 3.2 --core 0.12 --epsilon 0.00001 --samples 512 --snapshot-times 0,0.035,0.14 --with-evolved-winding --bundle-snapshots
```

The full N=128, seven-twist sweep is much more expensive and requires `--allow-expensive`:

```bat
run_gpu_dd32_native.cmd --N 128 --n-values 0,-3,-2,-1,+1,+2,+3 --t-end 0.14 --dt-max 0.000875 --box 3.2 --core 0.12 --epsilon 0.00001 --samples 1024 --snapshot-times 0,0.035,0.14 --allow-expensive --bundle-snapshots
```

Use the **separate postprocessing** script to analyze already exported snapshots, rather than rerunning the GPU, when testing interpolation order, seed radii or RK4 arclength step:

```bat
python trace_evolved_snapshots.py --manifest "<output-folder>\SNAPSHOT_MANIFEST.json" --snapshot-dir "<sibling-run-snapshots-folder>" --config "<output-folder>\CAMPAIGN_CONFIG.json" --interp-order 3 --passes 2 --seed-angles 4 --seed-radii 0.45,0.65 --step-fraction 0.25
```

This script requires the original `GPU_EXECUTION.json` and `OUTPUT_MANIFEST.json` in the same folder as the snapshot manifest and campaign configuration, verifies their SHA-256 entries, and writes a new create-only `EVOLVED_VORTICITY_WINDING.json` and its SHA-256 sidecar. It does not silently update a prior report or claim GPU execution. The live runner flag `--with-evolved-winding` performs the same host tracing during publication of a new GPU run.

## What WG14 does **not** establish

A signed field-line rotation number is measured relative to the **fixed original analytic reference centerline and torus-radial normal frame**, not an automatically advected/reconstructed moving vortex tube. A centerline may translate and deform during Euler evolution; a failure against the fixed tube can therefore signal movement rather than topological loss of the material filament. The native snapshots are Euler-evolved, but the **field-line tracer is not a Lagrangian fluid-particle tracer**, and a near-integer rotation number does not certify a closed filament, isotopy, helicity partition or conserved material-tube winding. Add centreline reconstruction/tracking, circulation, closure, seeded material tracers and independent C++ FP64/CUDA FP64 snapshot parity before a physical G8 PASS.

**Backend matrix:** native Intel oneAPI-SYCL DD32 `NOT_EXECUTED` in the source-release development environment; independent C++ FP64 snapshot parity `NOT_EXECUTED`; NVIDIA CUDA FP64 snapshot parity `NOT_EXECUTED`; existing historic A080 GPU results are not rebranded as v0.3.14. Never count the host field-line postprocessor as a separate executed GPU validation lane.
