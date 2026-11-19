# A081-v0.2.2 — Stochastic Saturation, adversarial Euler falsifier

**Release:** DEVELOPMENT / SCIENTIFIC RESULT NOT_EVALUATED until locally executed.

**Scope of v0.2.2:** output-directory repair only; v0.2.1 scientific method unchanged.

This is a versioned, **new** package; it does not overwrite A081-v0.2.0 or the original raw result archives. It updates v0.2.1 output paths after a Windows WinError 267 GPU report-generation failure was resolved in a short-path reproduction. **No GPU/Arc/CUDA solver was executed when preparing this release.**

## Research question

Can the dimensionless passive-marker geometry observable

\[
Q(t)=\frac{L_{\rm markers}(t)-L_{\rm markers}(0)}{L_{\rm markers}(0)}
\]

be statistically described by O'Hara et al.'s saturation *candidate*:

\[
Q_{\rm candidate}(t)=Q_{\rm sat}\left(1-e^{-t/\tau}\right),\quad t_0=0,\quad \tau>0 ?
\]

`Q` here is **not electric charge**, and the polygonal tracer length does not establish a material-vortex centreline. A statistically successful fit is not a proof of SST or an Euler attractor. A failed fit at insufficient resolution/time does **not** falsify SST.

## Pinned external scientific sources (not bundled)

- Euler Trajectory Generator **v0.4.0**; source hashes: `configs/PROVENANCE_PINS.json`. Runtime example:
  `C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0`.
- Canonical Framework **v1.1.2** within generator `_sst_runtime`, checked with its 163-file freeze manifest. Official certification modes are **not** automatically certified by this harness.
- **A075-v0.2.9** provides `experiment/euler3d.py`, `experiment/ruban.py`, and its primary Ruban T(2,3) seed. A075-v0.2.24 is a *separate* Gauss–Newton research addon, **not a drop-in substitute**.
- Source identity is established by SHA-256, not the misleading internal `VERSION='v0.2.0'` string in the source-pinned Python `resolver.run` module. That output directory name remains unchanged upstream; it is not proof of the wrong generator.

## Install (Windows CMD)

Keep the existing Intel XPU or NVIDIA CUDA-enabled PyTorch installation. **Do not replace it with CPU-only PyTorch.** In an existing environment containing `numpy`, `scipy`, `reportlab`, `pytest`, and a GPU-enabled `torch`:

```bat
set "SST_EULER_GENERATOR=C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0"
set "SST_A075_ROOT=C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.9"
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A081_Stochastic_Saturation\A081-v0.2.2
python -m pytest -q tests
python -m src.workflow --suite qualification --gpu arc --plan
python -m src.workflow --suite smoke --gpu arc --preflight
run_all.cmd arc smoke
```

For NVIDIA use `run_all.cmd cuda smoke` (strictly fails if CUDA hardware cannot execute the scientific kernel).

* `--plan` creates a run plan/report without accessing the external solver or claiming source or backend PASS.
* `--preflight` verifies exact source hashes/framework/seed, but executes **neither** backend.
* `run_all.cmd arc smoke` executes Python and Intel XPU at `N=32`, 11 samples: engineering parity **only**, guaranteed below core resolution minimum.
* `run_all.cmd arc convergence CONFIRM` executes a 9-scenario engineering convergence/sensitivity matrix (`N=64/96/128`, fixed `T=0.06`, 3 time steps, core and box sensitivities), **under-resolved** physically. It can be expensive.
* `run_all.cmd arc qualification CONFIRM` executes the high-cost matrix (`N=416/448/512`, fixed `T=0.06`, 3 temporal steps plus core and box checks). Requires sufficient GPU memory; NOT a material vortex qualification.
* `python -m src.workflow --suite qualification --gpu arc --only spatial_448 --confirm-cost` runs a single scenario for debugging, **never passes** convergence.

All suites use the **same physical/model final time within the suite** and each backend must run the actual Euler solver, not only a device probe. Any source drift, missing GPU, malformed output manifest, or wrong solver time grid is a hard block. CPU fallback for GPU is not allowed.

## Validation matrix / scientific limits

| Gate | Required | Status of this release before user runs |
|---|---|---|
| G0 | exact v0.4.0 / Framework v1.1.2 / A075-v0.2.9 SHA-256 | NOT_EXECUTED on user's working tree |
| G1 | actual pinned Python Euler evolution | NOT_EXECUTED |
| G2 | actual Intel Arc XPU or NVIDIA CUDA evolution | NOT_EXECUTED |
| G3 | matched seed/times and framework-backed backend parity | NOT_EXECUTED |
| G4 | relative Euler energy drift ≤ 2% per backend | NOT_EXECUTED |
| G5 | three-level spatial AND temporal Q convergence; core/box sensitivities separately | NOT_EXECUTED |
| G6 | 3 or more screened nonlocal re-encounters | NOT_EXECUTED |
| G7 | full vortex materiality/vorticity transport | NOT_IMPLEMENTED |
| G8 | official Framework FREEZE/BASIC/FULL/CERTIFY | NOT_EXECUTED |
| G9 | statistically independent saturation falsification | NOT_EVALUABLE without G5–G8 |

**Spatial resolution**: Ruban minor radius = `0.154` and box `L=10`; for `N=32`, nominal cells/radius `0.4928`, after 2/3 spectral retention `0.3285`. Four **retained** core cells require `N ≥ 390` for that box. This is a sampling heuristic, **not** a proof of resolved vorticity or finite-core convergence. The `core=0.42` provider's Gaussian smoothing width is **not** the Ruban minor radius and must be varied separately.

Three-level convergence here compares `Q(t)` on common explicit times. It is an engineering **screen** only, not a convergence theorem. Source model units have not been calibrated to SST's SI constants.

The model fit compares exponential, zero, linear and quadratic by training corrected Akaike information criterion and chronological held-out root-mean-square error. Requires 16+ time samples, large enough saturation amplitude, ≥90% fitted saturation and outperforming controls. Backends' shared discretization can produce shared physical modeling errors.

## Output location (new in v0.2.2)

Set **`A081_OUTPUT_BASE`** to the directory containing the final versioned ZIPs.
Relative values are resolved against the **version directory**, not the current CMD working directory. If unset, the default is exactly `../A081-v0.2.2_outputs`.

```bat
set "A081_OUTPUT_BASE=..\A081-v0.2.2_outputs"
run_all.cmd arc smoke
```

Expected output names (one unique UTC timestamp per run):

```text
A081_Stochastic_Saturation/
  A081-v0.2.1/                          # preserved
  A081-v0.2.2/                          # this source package
  A081-v0.2.2_outputs/
    A081-v0.2.2-20261107T123456000000Z.zip
    A081-v0.2.2-20261107T123456000000Z.zip.sha256
```

The ZIP contains `result_ledger.json`, the per-run PDF report, both solver logs, and all preserved raw provider outputs. Nothing overwrites earlier runs or old version directories.

**Important Windows path-length fix:** the generator runs in a *separate short workspace* (default: `%TEMP%\a081w\<UTC_RUN_ID>`), avoiding nested provider/report paths under the very long SST-Workbench tree. `A081_WORK_BASE` optionally overrides the staging location if your TEMP directory is itself too deep:

```bat
set "A081_WORK_BASE=C:\workspace\_a081_short"
```

The workspace is **retained** for provenance and inspection; it is not automatically deleted. Its complete contents are also included in the versioned ZIP. Use the `.sha256` sidecar to validate the final archive. Default output location changes only: no solver, source pin, numerical threshold, model, or backend logic is modified.

## References

```latex
\bibitem{OHara2026}
T. F. O'Hara, A. C. Barnes, J. W. E. Drewitt, N. C. Dawes,
and K. L. Aplin (2026),
"It takes two to tribo: Stochastic charge evolution in repeated binary
collisions of acoustically levitated particles,"
Physical Review E 114, 045409.
https://doi.org/10.1103/p9zp-hf26

\bibitem{Thomson1869}
W. Thomson (Lord Kelvin) (1869),
"On Vortex Motion," Transactions of the Royal Society of Edinburgh 25, 217--260.
```
