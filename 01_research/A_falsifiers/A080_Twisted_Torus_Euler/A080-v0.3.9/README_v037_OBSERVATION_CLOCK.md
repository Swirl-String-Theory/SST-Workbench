# A080-v0.3.7 — primary growth observable: six actually computed observation times

## Change of science protocol

Primary `sigma(n)` fits ONLY actual integrated paired-Euler distances at
`T*[0.30,0.40,0.50,0.60,0.70,0.80]`. No interpolation enters the primary
measurement. The RK4 timestep scheduler clips the next Euler step to land on
these physical times. This is a **new protocol**, not a silent bugfix to frozen
v0.3.6. C++17 FP64, NumPy reference, PyTorch Intel FP32 screening, Intel Arc
DD32, and NVIDIA CUDA FP64 must use the same contract.

Historical 12-point interpolated `A080-GROWTH-FIT-2` is retained under
`fit.interpolated_v036_diagnostic`, not promoted. At most 5 steps per twist,
older trajectories cannot provide six actual observation points and fail closed.

## What the signed evidence records

`fit.schema=A080-GROWTH-FIT-3`, `fit.contract_sha256`, `fit.raw_trajectory_sha256`,
`fit.primary_time_grid`, `fit.raw_sample_indices`,
`fit.actual_measurement_times`, `fit.log_distance_at_actual_times`,
`fit.actual_fit_evidence_sha256`, `fit.status`. The original full times and
paired-distances are always retained per case.

## First runs at N=32 (same box, core, epsilon, samples as N=32 v0.3.6)

```bat
run_gpu_cuda_fp64.cmd --N 32 --n-values 0,+2 --t-end 0.035 --dt-max 0.0035 --box 5 --core 0.25 --epsilon 0.0001 --samples 256
run_gpu_dd32.cmd --N 32 --n-values 0,+2 --t-end 0.035 --dt-max 0.0035 --box 5 --core 0.25 --epsilon 0.0001 --samples 256
run_gpu_cuda_fp64.cmd --N 32 --n-values 0,+2 --t-end 0.035 --dt-max 0.00175 --box 5 --core 0.25 --epsilon 0.0001 --samples 256
run_gpu_dd32.cmd --N 32 --n-values 0,+2 --t-end 0.035 --dt-max 0.00175 --box 5 --core 0.25 --epsilon 0.0001 --samples 256
```

For N=64 spatial refinement, **explicitly pin** `--box`, `--core`,
`--epsilon` and `--samples` at both resolutions, and use a time-step policy
appropriate to each resolution; otherwise the old `N>32` preset changes the
physical experiment. Nominal core overlap at a=0.25 remains a physical
qualification blocker even with perfect numerical time convergence.

**Status**: new code verified without Arc/CUDA hardware on build host;
actual hardware execution and physical certification still pending.
