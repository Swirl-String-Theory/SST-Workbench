# A081-v0.3.0 — Finite-Core Ruban Trefoil & Repeated-Interaction Falsifier

**Status: DEVELOPMENT / SCIENTIFIC VERDICT: UNRESOLVED / FULL PYTHON–GPU RUN: NOT_EXECUTED IN RELEASE ENVIRONMENT.**

This is a NEW, independent v0.3.0 experimental branch. A081-v0.2.4 is left frozen as the completed *temporal gatepatch*. Previous v0.2.4 passive-marker evidence is not promoted to material-core certification.

## 1. Exact question

> Does the genuinely evolving 3-D incompressible, inviscid Euler vorticity field initialized from the hash-pinned Ruban T(2,3) trefoil, with finite Gaussian core and optional second closed vortex ring, produce repeated, separately verifiable nonlocal interactions and an observable Q(t) consistent with exponential saturation rather than linear or quadratic alternatives, under core, resolution, time, box and independent-implementation variation?

The observable is the fractional length change of a **material loop** carried by the evolving velocity:

    Q(t) = [L_material(t) - L_material(0)] / L_material(0).

The candidate, adapted as a **mathematical hypothesis** from O'Hara et al. (2026), is:

    Q(t) = Q_sat [1 - exp(-(t-t0)/tau)], t>=t0, with t0=0.

Q **is not electric charge**. A material-advected curve is not automatically an independently certified vortex-centerline. No one may infer a new conservation law or physical charge transfer from these tests.

## 2. Source provenance and real solver lanes

- **Pinned Ruban:** A075-v0.2.9, `experiment/ruban.py` and exact 2048-point reconstructed seed with R=1, minor torus radius B0=0.154. The original Ruban perturbation is unknown. The Gaussian spectral core `sigma` is *not* Ruban's filament delta=0.05 or xi≈0.017437.
- **Reference lane:** `experiment.euler3d.Euler3D` from A075-v0.2.9, SciPy + NumPy, `float64/complex128`, actual 3-D periodic Euler evolution of a finite-width vorticity field.
- **Second lane:** NEW independently coded PyTorch spectral Euler RHS/RK4 using real Intel Arc XPU or NVIDIA CUDA, `float32/complex64`, actual GPU FFT evolution; no implicit device fallback.
- **Generator:** pinned Euler Trajectory Resolution Generator v0.4.0 is source-checked and **actually run** once for the first isolated Ruban case as a separate *passive-marker* baseline. It is **not** the material solver, and its numerical outputs cannot substitute for the full-vorticity calculations.
- **Framework:** pinned Canonical Framework v1.1.2; the 163-file source freeze is checked using the generator bootstrap. Running the full Framework certification pipeline remains a separate gate G8.

The two finite-core evolution lanes intentionally begin from the **same A075 initial spectral velocity field** to isolate their numerical dynamics. Independent initialization/deposition and material-tube topology certification remain open.

## 3. Windows installation

Extract as a *new sibling directory*:

    C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A081_Stochastic_Saturation\A081-v0.3.0

From its CMD window:

```bat
set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
set "SST_EULER_GENERATOR=%SST_WORKBENCH_ROOT%\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0"
set "SST_A075_ROOT=%SST_WORKBENCH_ROOT%\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.9"
set "A081_OUTPUT_BASE=..\A081-v0.3.0_outputs"
set "A081_WORK_BASE=C:\a081w"
python -m pytest -q tests
python -m src.finite_core_workflow --suite smoke --gpu arc --plan
python -m src.finite_core_workflow --suite smoke --gpu arc --preflight
run_all.cmd arc smoke
```

GPU drivers and the appropriate device-specific PyTorch wheel must already be installed. `torch` with a CPU build **does not meet** the Arc/CUDA requirement. A `--plan`/`--preflight` archive contains no Euler validation.

The runner also optionally calls `%SST_WORKBENCH_ROOT%\SST_ENV.cmd` when it exists and fills in missing source environment variables itself.

## 4. Heavy-run sequence (explicit consent required)

The `pilot`, `qualification` and `interaction` suites may require hours or considerable memory; inspect the plan first. They have no default CPU/GPU fallbacks.

```bat
python -m src.finite_core_workflow --suite pilot --gpu arc --plan
run_all.cmd arc pilot CONFIRM

python -m src.finite_core_workflow --suite qualification --gpu arc --plan
run_all.cmd arc qualification CONFIRM grid_n256
run_all.cmd arc qualification CONFIRM grid_n288
run_all.cmd arc qualification CONFIRM grid_n320
```

**Note:** The `--only` option runs a *partial* suite and MUST NEVER produce a complete G5 convergence certificate. To obtain the full qualification ledger, run the full suite after checking GPU memory/cost:

```bat
run_all.cmd arc qualification CONFIRM
```

A separate long two-component test is:

```bat
run_all.cmd arc interaction CONFIRM
```

Replace `arc` by `cuda` only on a real NVIDIA CUDA-equipped host. The `interaction` run has T=1.0 and dt=0.002 (500 steps), with two independently closed initial vortex contours; no external forcing, reconnection rule or imposed knot motion. The solver is 3-D *periodic* Euler, not free-space Biot–Savart.

## 5. Output contract

`A081_OUTPUT_BASE` defaults to `../A081-v0.3.0_outputs/` with immutable per-run names:

    A081-v0.3.0-<UTC_RUN_ID>.zip
    A081-v0.3.0-<UTC_RUN_ID>.zip.sha256

The ZIP contains `result_ledger.json`, and per backend/scenario `diagnostics.json` and `timeseries.npz` including material Q, energy, enstrophy, helicity, divergence, Cauchy-stretch proxies, closed-loop final coordinates and low-frequency Fourier velocity coefficients. Solver errors are saved even if the run cannot qualify. New runs do not overwrite old archives. `A081_WORK_BASE` is the independent short staging directory, essential for Windows path constraints.

## 6. Science & falsification limits

- Dimensionality: all coordinates and times are model units. Do not compare to SI without an explicit dimensional map.
- Euler idealization: exact continuum vortex-lines are frozen-in; the discretization and core smoothing may introduce numerical transport errors. The new code evolves *the whole vorticity field*, but Cauchy probe tests and an advected material loop do **not** independently prove tube topology preservation.
- Resolution floor: require >=4 **de-aliased retained effective cells** across Gaussian sigma and Ruban minor radius. Qualification N=256/288/320 at L=4, sigma=0.10 passes the *geometric resolution screen*, not convergence automatically.
- Kernel check: Gaussian and two-Gaussian mixture profiles are separate initial vorticity models, not guaranteed to describe the same physical core.
- Encounter detection: separated local minima in two-loop distance below 3 sigma are only **proximity events**, not collisions/reconnections. Need >=3 separated events; zero events is valid non-support.
- Hypothesis: exponential fit competes against linear/quadratic on held-out times, and only long converged runs with independent event and materiality gates may promote the conclusion.
- No **G9** physical PASS is possible solely from the current screening machinery. The status must remain `NOT_EVALUABLE` until a future, separately certified protocol supplies a sufficiently long interaction ensemble, flux/topology checks and numerical independence.

See [`docs/VALIDATION.md`](docs/VALIDATION.md) and [`docs/CHANGELOG.md`](docs/CHANGELOG.md).

## 7. References (copy-ready LaTeX)

```latex
\bibitem{OHara2026}
T. F. O'Hara, A. C. Barnes, J. W. E. Drewitt, N. C. Dawes,
and K. L. Aplin (2026),
"It takes two to tribo: Stochastic charge evolution in repeated
binary collisions of acoustically levitated particles,"
Physical Review E 114, 045409.
https://doi.org/10.1103/p9zp-hf26

\bibitem{Ruban2018}
V. P. Ruban (2018),
"Long-Lived Quantum Vortex Knots,"
JETP Letters 107, 307--312.
https://doi.org/10.1134/S0021364018050120
```
