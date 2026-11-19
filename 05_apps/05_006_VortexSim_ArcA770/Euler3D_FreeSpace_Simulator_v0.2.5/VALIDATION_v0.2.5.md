# Euler 3D Free-Space Simulator v0.2.5 — release validation

## Changes
- Fix synthetic provider archive regression tests on Windows with populated `SST_EULER_GENERATOR`, `SST_CANONICAL_FRAMEWORK`, and `A075_ROOT`: autouse test fixture unsets these vars **for test scope only**. Real provider source verification remains fail-closed and unchanged.
- Uniform even grid limit `16 <= N <= 256` in desktop Spinbox, Vulkan slider, RunConfig and GUI automatic repair. User confirmation required for GUI desktop N>128. The high-N GPU algorithm was **not executed** here, nor was the physical spatial convergence certified.
- The previous 100-step default could stop t_final=0.06/dt=0.0005 at t=0.05. New `max_steps=10000` default allows full time if all other constraints pass. It is not a guarantee of stability, storage availability or physical validity.
- ARCHIVE produces a PDF with visual plots, all encountered run ledgers, independent qualitative scientific conclusions, source scope, and research gates. The PDF is inside the full output ZIP and directly available as `...-outputs/report.pdf`.
- `-REPORT_ONLY.zip` includes diagnostic evidence (per-run config, result ledger, provenance, sampled diagnostics, report and audited field comparison CSV when provided) without full vector arrays. Do not treat it as equivalent to the raw field archive.
- Metadata scans of giant ZIP archives do not load `.npz` content; missing ledgers become `UNKNOWN_NO_RESULT_LEDGER`.
- The full-field differences plot is sourced from `--field-csv` only, identified explicitly as independently audited external data; no new full-array L2 results are inferred from JSON diagnostics.

## Test evidence
- 62 / 62 Python regression tests: PASS in the provided container.
- Integration test confirms output ZIP contains PDF and summary; light ZIP contains metadata but no NPZ.
- PDF generated from two real provided input ZIP archives containing 5 run ledgers: 4 COMPLETED_EXPLORATORY, 1 MAX_STEPS_REACHED. Note the latter did not reach requested t_final.
- The adjacent-grid full-field chart uses an external CSV from the previous audit (N=48/64,64/80,80/96). Source file checksum recorded in outputs.
- Windows Tk desktop GUI high-N behavior: NOT_EXECUTED here.
- Intel Arc GPU code path above N=96: NOT_EXECUTED here.
- Native Intel Arc/CUDA and Framework v1.1.2 CERTIFY: NOT_EXECUTED here.
- Euler spatial/time/core/box convergence; trefoil material stability: UNRESOLVED.

## Unchanged solver source from v0.2.4
- `free_euler/free_space.py`
- `free_euler/torch_space.py`
- `free_euler/geometry.py`
- `free_euler/static_energy.py`

## Quality note
The sample report's five input runs reflect uploaded existing ZIPs, not new Euler simulation executions. File hashes and numerical measurements derive from the existing user runs and supplied independent comparison CSV. Science is NOT CERTIFIED.
