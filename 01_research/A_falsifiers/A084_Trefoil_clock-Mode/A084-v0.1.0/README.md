# SST Trefoil Clock-Modes v0.1.0 — physical falsifier (development)

**Scientific status:** RESEARCH / NOT CERTIFIED. New source; no previous A-family version overwritten. Family catalog ID intentionally PENDING until checked against the local authoritative `catalog_index.json` / `family_hierarchy.json`.

## Falsifiable question

Does an isolated, finite-core Ruban T(2,3) trefoil admit a **stable intrinsic 3D incompressible Euler mode** whose frequency changes under a **fully backreacted vortical background**, and is that shift explained by the **mass, constrained stiffness, and gyroscopic coupling of that same mode**?

This package deliberately separates four distinct claims:

1. **Established:** background vorticity can shift Euler spectra (e.g. inertial waves).
2. **Screenable here:** a time-dependent self-consistent Ruban + shear initial value problem has a reproducible response to a material seed deformation.
3. **Unproven:** there exists an intrinsic isolated stable Ruban eigenmode or Floquet mode.
4. **Unproven:** a clock-universal, relativistic or electromagnetic interpretation follows.

## Source contract and implementation

- Analytic Ruban seed `R0=1`, `B0=77/500`, `Gamma=2*pi`. Gaussian finite-core vorticity at **declared, independently chosen** width `core_radius`. The Ruban filament regularization `delta=0.05` is NOT the same physical quantity.
- `src/trefoil_clock/cpu.py`: independent `float64` NumPy three-dimensional pseudo-spectral incompressible Euler base **and its exact tangent-linear Euler equation**, with two-thirds dealiasing, Leray projection, classical fourth-order Runge–Kutta.
- `src/trefoil_clock/gpu.py`: actual Torch on Intel XPU or NVIDIA CUDA, with device preflight and **no CPU fallback**; FFT and dynamics execute on GPU. This solver has not been run on a GPU in the delivered environment.
- Nonlinear initial condition: `u = P(curl^-1(omega_Ruban) + A sin(k y) e_x)`; the background is *not frozen*: all terms including vortex–background and background–vortex interactions evolve in one unforced Euler velocity field.
- `src/trefoil_clock/modal_response.py`: candidate M, G and energy-Hessian calculations for a supplied **same-mode divergence-free displacement basis**; bundled demonstration modes are deliberately labeled exploratory and are **NOT the observed Ruban mode**. No effective mass/stiffness explanation can pass until mode reconstruction, relative equilibrium and augmented constrained energy are certified.
- Included original-source manifest (208 SHA-256 checks) for Euler Trajectory Resolution Generator v0.4.0 and Framework v1.1.2 freeze record, retrieved from the project source. `SST_EULER_GENERATOR_ROOT` and `SST_A075_SOURCE_ROOT` are hash-checked in qualification mode. The frozen upstream code is not copied, altered or falsely claimed as executed. The separate `run_upstream_baseline.cmd` adapter calls the genuine pinned v0.4.0 A075 Euler solver and executes one RK4 step when both original trees are available; **that adapter has NOT been executed in the delivered environment**. The new tangent-linear solver is an independent implementation for later comparison.
- The upstream v0.4.0 source pinning is an integration prerequisite, not evidence of Euler science. A separately verified upstream execution and full FP64/precision-parity comparison must still be added for physical certification.

## Windows (development smoke)

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\<family_slug>\<version>
python -m pip install -r requirements.txt
run_smoke.cmd
```

The smoke test intentionally uses `N=24`, which **does not resolve the finite core**. It proves only that the code runs and basic properties hold. No measured peak at smoke resolution qualifies as a knot eigenfrequency.

## Strict source preflight & qualification (expensive; no automatic execution)

```bat
set SST_EULER_GENERATOR_ROOT=C:\workspace\projects\SST-Workbench\<path-to-original-generator-v0.4.0>
set SST_A075_SOURCE_ROOT=C:\workspace\projects\SST-Workbench\<path-to-A075-original>
run_qualification.cmd
```

The qualification config uses `N=256, L=5, core=0.12`, satisfying the minimal **4 effective cells per core** under the 2/3 spectral cutoff. This does not mean the physical seed's topology/contact/core profile are certified. Because the memory and computational demands are substantial, `confirm_memory` initially remains false, and further spatial/temporal/core/box sweeps are prerequisites. On 16 GB Arc hardware VRAM must be checked before execution: a single `N=256` full Euler RK4 process can exceed memory.

For a *genuine upstream Euler v0.4.0 baseline* (requires both original pinned trees):

```bat
run_upstream_baseline.cmd
```

For a *real* GPU screening run (keep Torch XPU/CUDA installed):

```bat
run_gpu.cmd xpu
rem or run_gpu.cmd cuda
```

No GPU engine is run automatically by `run_all.cmd`. A matching CPU + actual GPU pair must have identical config and initial field hashes before parity can be claimed. FP32 Euler calculations are **screening only**; DD32 tracer compensation is not FP64 Euler physics.

## Current gates

| Gate | Hard condition | Default |
|---|---|---|
| G0 | Original v0.4.0 + v1.1.2 + A075 exact hashes | BLOCKED until local sources supplied |
| G1 | Correct geometry, topological embedding, >=4 effective cells | BLOCKED at smoke |
| G2 | Independent conservation, divergence and numerical convergence | Smoke-only diagnostic |
| G3 | Full relative equilibrium including rotation **or** stable periodic orbit | UNRESOLVED |
| G4 | Isolated stable intrinsic eigenmode / Floquet multipliers | BLOCKED |
| G5 | Same evolved Euler field; background fully backreacts | Code path only; not physical qualification |
| G6 | Physical M/K/G all from certified SAME mode and constrained Hamiltonian | BLOCKED |
| G7 | Independent CPU float64 and actual XPU/CUDA execution | BLOCKED |
| G8 | Spatial, temporal, finite-core, box and perturbation ladders | BLOCKED |
| G9 | Cross-mode clock universality / gravity or GR comparison | NOT EVALUATED |

## Scientific stop conditions

- If there is no relatively steady/periodic base: **stop intrinsic eigenmode claim**; do not relabel a transient FFT peak as an eigenvalue.
- If translation-only residual is low, this still does **not** remove rotation; derive actual frame rates and check the full residual.
- If material vortex tube identity and conservation cannot be reconstructed: **stop stability claim**.
- If M, K, G modes are not identical to the fitted eigenmode, or K is from unaugmented energy: **stop mechanism claim**.
- If one real GPU backend, exact seed hashes, or convergence ladder is absent: **no certified PASS**.
- For a clock claim, require normalized frequency shifts of at least two independent material modes to agree within pre-registered tolerance; no CODATA alpha, h, c or electron rest mass in blind input.

## Output structure

All program output belongs in sibling `../SST_TrefoilClockModes_v0.1.0-outputs/`. The runner writes immutable per-case `run.json` and `timeseries.csv` and explicitly qualified status. The report generates `FALSIFIER_REPORT.pdf` and `tangent_projection.png`. `scripts/pack_outputs.py` generates sibling ZIP plus SHA-256. No target constants/reveal keys are ever placed in the blind archive. No paper-grade result is claimed in this initial version.

See `docs/MATHEMATICS.md`, `docs/GATES.md` and `docs/REFERENCES.tex` for the equations and assumptions.
