# v0.2.5 — ARCHIVE reporting and GUI/input repairs

## Scope
1. GUI grid even N in [16,256] consistently in desktop, Vulkan, validation and verified repair suggestions. Interactive desktop warns and requires explicit confirmation for N>128; GPU device/RAM/disk still have their own limits.
2. Isolated synthetic provider archive tests against user Windows environment variables. **No** weakening of live Generator/Framework fail-closed source checks.
3. Increased `RunConfig.max_steps` default 100 -> 10000. Previously t_final=0.06 at dt_cap=0.0005 needed 120 time steps and could stop early at 100; new default permits completion if stability and resources allow. Still log actual_time and run_status.
4. `run_all.cmd ARCHIVE` writes `Euler3D_FreeSpace_Simulator_v0.2.5-outputs/report.pdf`, `all_runs_summary.csv`, `all_runs_summary.json`, and ZIP with those files. It also creates an independent `-REPORT_ONLY.zip` with the PDF, source configs, ledgers, provenance, diagnostics (possibly sampled) and audit tables, without huge NPZ files. Graphs: initial reconstruction versus N, discrepancy between energy diagnostics versus N, energy evolution for selected runs, and optionally field-pair audit curves from supplied CSV.
5. Default report combines current-version and sibling-version outputs (metadata only); external large ZIP archives are opt-in, read without extracting volumetric `.npz`. External run archives are **never** copied into the output ZIP.
6. Reports include every discovered run, including those without result_ledger.json (flagged UNKNOWN_NO_RESULT_LEDGER), and stopped runs (MAX_STEPS_REACHED). Identical contents count as duplicates, not independent replications.
7. No engine physics kernels changed. Scientific certification remains UNRESOLVED.

## Running on Windows

```bat
run_all.cmd TEST
run_all.cmd ARCHIVE
run_gui.cmd DESKTOP
```

To add runs from large ZIP files stored elsewhere on your own PC **without uploading**:

```bat
python -m free_euler archive --run-source "D:\runs\run1.zip" --run-source "D:\runs\run2.zip"
```

Optional, if a validated pairwise field-norm CSV exists:

```bat
python -m free_euler archive --field-csv "D:\reports\field_pairs.csv"
```

This is an **imported external** field-convergence graph. The command does not load full 3D arrays, so no field-pair L2 result is invented when such a CSV is absent. A copy and checksum of the supplied CSV are included in the result archive.

## Scientific limits
The report is diagnostic, not a certificate. Preservation of energy to FP32 display precision, or agreement of CPU/GPU implementations sharing a discretization, does not establish Euler convergence, finite-core energy closure, or trefoil stability. If an archive contains a run stopped at MAX_STEPS_REACHED, it is not counted as completed.
