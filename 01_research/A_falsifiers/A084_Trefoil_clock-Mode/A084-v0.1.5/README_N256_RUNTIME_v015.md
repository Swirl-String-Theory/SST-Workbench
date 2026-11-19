# A084-v0.1.5 — N=256 actual-allocation campaign (DEVELOPMENT)

**User-requested change:** do not stop N=256 merely because a theoretical estimate is higher than a configured RAM/VRAM budget. For the explicitly named runtime-only configs, let actual NumPy/OS/SYCL allocations and real numerical errors determine whether the attempt can run. Estimates remain in the audit, not as permission gates. All original v0.1.4 defaults remain strict.

## Prerequisites

- Windows 11 and Python with `requirements.txt` installed; use an **Intel oneAPI developer prompt with MSVC x64** for GPU build.
- Run `build_dd32_native.cmd` once in this version if `vendor\a080_native_sycl\a080_native_dd32_euler.exe` is absent. Source hash pins and real GPU device probe remain mandatory.
- Save other work first: actual N256 allocations may exhaust physical RAM/VRAM, trigger page-file growth, fail with `bad_alloc`, reset the display driver or terminate the process. That is intentionally no longer forbidden by a *guess*. It is not guaranteed that Windows survives a severe host memory pressure event without interruption.

## Quick run commands

Start with the GPU native **N256 one-background short-duration real allocation & Euler integration**:

```bat
run_dd32_n256_try.cmd
```

If this runs through successfully, try the longer three-background paired nonlinear Euler screen:

```bat
run_dd32_n256_screen.cmd
```

Separately, run the **CPU FP64 N256 G3 material-tracker one-step probe**, which **does not run on the GPU**:

```bat
run_g3_material_n256_try.cmd
```

Each command creates a timestamped output run folder and a separate `launch_...` folder in `..\A084-v0.1.5-outputs`, including `LAUNCH.json`, `OUTCOME.json` and `console.log`, even when the child returns an error. CPU may terminate abruptly on real system allocation failure; the launcher reports incomplete status, not a scientific failure. Do not rerun the heavier screen until the short-duration allocation probe has completed.

## Actual size vs old estimate

The earlier `25.31 GiB` was a **conservative estimate**, not observed GPU memory. Reading the exact unmodified native code gives **19 complex DD32 three-vector device buffers**. Each buffer is `3*N^3*16` bytes. At N256 the *explicit main buffers* total exactly **14.25 GiB**, plus `invk` about **0.125 GiB**, other minor allocations and driver workspaces; available video memory and allocator fragmentation are unknown. It is therefore reasonable to ask the runtime rather than treat the earlier figure as an allocation fact. This size calculation is not a promise that N256 fits on Arc A770 16 GiB.

## Scientific ceiling

The GPU A080 worker computes two non-linear Euler paths and a pair-separation diagnostic; it does **NOT** implement the material G3 tracer or the exact tangent-linear G4 eigensolver. CPU material G3 remains `UNRESOLVED`; G4 remains `BLOCKED_G3`. A successful N256 probe qualifies only execution / numerical screening, not topology, relative equilibrium, periodicity, clock-frequency shift or CPU/GPU field parity. No framework certification is asserted.

Original pinned vendor `.cpp` and `dd32_math.hpp` remain byte-identical. Source manifests are regenerated for v0.1.5. Do not overwrite v0.1.4 or its outputs.
