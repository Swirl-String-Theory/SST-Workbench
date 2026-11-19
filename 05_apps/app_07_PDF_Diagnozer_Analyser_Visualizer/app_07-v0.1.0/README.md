# Euler 3D — Diagnoser–Analyser–PDF Visualizer v0.1.0

A standalone **post-hoc, read-only** scientific report generator for Euler 3D Free-Space Simulator GUI output campaigns, v0.2.2, v0.2.3, v0.2.5 and later compatible ledgers. Does **not** modify simulation source, inputs or outputs, and **does not execute Euler dynamics**.

## What it builds

- `report.pdf`: comprehensive research paper including equations, derivations, problem statement, true seed XYZ views at equal axis scale `(1,1,1)`, the Ruban `B0=77/500` parameter, numerical algorithm, physical and numerical energy, charts, per-run tables, a complete gate matrix, falsification experiments, bibliography, dimensional analysis and per-run evidence appendix.
- `report.tex`: complete editable standalone LaTeX source; `figures/*.png`: high-resolution reusable plots.
- `run_inventory.csv`: all identifiable run records, backend, numerical settings, completion status, fingerprint and energy diagnostics.
- `analysis_summary.json`, `gate_ledger.json` and `MANIFEST_SHA256.txt`: machine-readable findings and source-provenance/evidence labels.
- `<output_folder>_REPORT_ONLY.zip`: portable, lightweight PDF + LaTeX + figures + provenance package, excluding large field arrays.

## Windows GUI

```
python -m pip install -r requirements.txt
run_diagnoser.cmd
```

Select one or more ZIP files or output directories. The dialog can read large original GUI run ZIP archives **without decompressing the NPZ field arrays**, so it works on 500 MB - 1.8 GB runs. The input is used read-only.

**PDF engine:** use a local TeX Live or MiKTeX installation containing `pdflatex` and `lmodern`, `amsmath`, `booktabs`, `tabularx`, `geometry`, `hyperref`, `microtype`, `fancyhdr`. `--engine none` saves full editable `report.tex` and figures if TeX is unavailable; a PDF cannot be compiled until you install TeX.

## Command line

```
python -m euler_diagnoser --source "C:\MyRuns\Euler3D_FreeSpace_Simulator_v0.2.5-REPORT_ONLY.zip" --out "C:\MyRuns\Analysis"
python -m euler_diagnoser --source "D:\Euler3D-v0.2.2-outputs" "D:\Euler3D-v0.2.3-outputs" --out "D:\Euler3D-analysis"
python -m euler_diagnoser --source "D:\run_a.zip" "D:\run_b.zip" --seed "D:\seed.xyz" --out "D:\Euler3D-analysis"
python -m euler_diagnoser --source "D:\REPORT_ONLY.zip" --field-csv "D:\field_pairs.csv" --out "D:\Euler3D-analysis"
```

### Data interpretation

1. Default source is `RUBAN_T2_3_B0_77over500_N4096_NOMINAL.xyz`; its exact parameterization is:
   `x=(1+B0 sin 3t) cos 2t`, `y=(1+B0 sin 3t) sin 2t`, `z=B0 cos 3t`, `B0=77/500`.
2. Seed plots have equal metric X/Y/Z unit scales. A user-supplied seed that differs from the nominal formula is **reported as different**, not silently treated as Ruban.
3. **`B0` is geometric amplitude; `sigma` is a separate physical vorticity-kernel width; `h=L/N` is grid spacing; `0.35h` is the *numerical Green-kernel regularization* in the supplied v0.2.5 code.**
4. `REPORT_ONLY.zip` includes only **sampled** diagnostics, not enough for independent full-field spatial convergence or CPU/XPU parity recomputation. Optional `--field-csv` imports external precomputed comparisons with explicit external-audit provenance.
5. By design no calculation is promoted to physical PASS merely because a CSV plot improves or a GPU backend ran. The rendered PDF says **DEVELOPMENT / UNRESOLVED**.
6. Supports `--engine pdflatex`, `--engine lualatex`, `--engine none`.

## Copy near the simulator

You may unzip the standalone package inside `05_apps\05_006_VortexSim_ArcA770\` or anywhere else. It does not depend on importing the simulator Python package or changing its archived versions. Future versions can add a hook in `run_all.cmd ARCHIVE`, but this release makes no changes to your frozen simulator.

## Caveats

- The report documents the actual zero-padded convolution and mollifier; it does not mislabel this as an implemented Vico--Greengard--Ferrando algorithm.
- By default no NPZ arrays are opened. With `--audit-fields` the tool can locally load **only selected final snapshots** from original output ZIPs and recompute guarded-memory CPU/GPU and cross-grid L2 comparisons, with cell-centered trilinear interpolation. This changes the memory and I/O requirements and is not a certification of an Euler convergence order.
- The PDF includes established equations plus labeled SST research-track candidate energies; there is no inference of physical particle mass or soliton stability.
- Metadata provenance cannot cryptographically bind results to exact source without external attestations. The tool hashes the supplied seed and its **generated report artifacts**, and does not claim to rehash omitted 1.8 GB datasets.

## Optional local full-field analysis (large raw ZIPs)

```bat
python -m euler_diagnoser --source "D:\runs\run_cpu.zip" "D:\runs\run_xpu.zip" --audit-fields --max-field-grid 128 --max-memory-gib 4 --out "D:\runs\FullFieldReport"
```

Matched numeric config values are compared after rounding to 7 decimal places, because FP32 and FP64 serializers may produce different final digits; exact geometry hashes remain required. The opt-in audit uses a temporary file for one NPZ member rather than loading a whole 1.8 GB archive, compares matched final time stamps and configurations, uses cell-centered trilinear interpolation for different grids, and records any skipped pairs with explicit reasons. Leave `--audit-fields` OFF for the lightweight REPORT_ONLY workflow. Local recomputation of field norms remains an exploratory gate, not Euler physics certification.
