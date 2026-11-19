# A080 (provisional catalog ID) — Twisted torus knot Euler growth falsifier v0.1.0

**Development only; physical result UNRESOLVED.** Date: 2026-10-30.

Question: does some nonzero integer **imposed internal vorticity pitch** `n=-3,..,+3` reduce the finite-time separation growth of a pair of 3D incompressible inviscid Euler trajectories compared with `n=0` for identical analytic Ruban `T(2,3)` knot geometry? This is an adversarial numerical test, not an assertion that `n=3` is stable.

## What is implemented

- Closed analytic torus `T(p,q)` seeds with default Ruban-style `p=2,q=3,b=77/500`, normalized geometry. The default uses an analytic parametric source, **not** a qualified `E010-v0.4.0` record.
- Gaussian finite-core vorticity: axial component plus **physical transverse vorticity** proportional to integer `n`, Fourier solenoidal projection, velocity recovery from curl.
- Real **3D unforced incompressible Euler** solved with 2/3-dealiased Fourier-pseudospectral, 4-stage RK4, periodic boundary conditions. The initial core is finite; no frozen core or filament evolution shortcut.
- Per `n`, matched perturbed versus unperturbed trajectories, identical deterministic divergence-free perturbation; report `sigma(n)` and `delta_sigma(n)`, energy/helicity/divergence metrics, source hashes.
- 6 passing automated checks and deliberately under-resolved smoke run.
- Framework v1.1.2 RC2 overlay: generated instance uses its own manifest-verified `_sst_runtime/`, original `run_all.cmd`, structured science/geometry contracts, gate plan, and detailed 16-section LaTeX preregistration. `backend_matrix.py` reports **one real Python science backend** only: C++/GPU intentionally `NOT_IMPLEMENTED` and Framework must return non-certification.

## What is NOT implemented / why physical status cannot be promoted

- Exact integer post-projection vorticity-field winding is **not proved** (integer n labels imposed raw pitch).
- Native C++ and GPU scientific 3D Euler kernels, backend numerical parity and accepted 2-of-3 execution.
- Certified 3-level spatial and time-step convergence, finite-core and box-size independence, held-out perturbation families, symmetry-reduced shape stability, Euler volume-flow knot reconstruction and isotopy.
- Full physically validated E010 atlas read-only bridge/production admission. E010 v0.4.0 marks Ruban records `RESEARCH_GEOMETRY_UNADMITTED`.
- The framework v1.1.2 RC2 itself is **not** `CANONICAL_FROZEN` according to its 2026-10-30 `RELEASE_INFO.json`.

Even if a raw `delta_sigma < 0`, **no physical YES can be reported** until the full numerical and independent-backend gates pass. A zero or positive difference in a qualified scan can exclude stabilizing `n` only within the registered parameter domain.

## Run local technical tests

```cmd
python -m pip install -r requirements.txt
python -m pytest -q tests
python run_science.py --config configs/smoke.json --label smoke
```

Create-only diagnostic artifacts: `A080_Twisted_Torus_Euler_Growth_v0.1.0_smoke_<UTC>-outputs/`, `.zip`, `.zip.sha256` beside the source directory. These artifacts are intentionally separate from Framework's protected production run identity.

## Install into the actual locally stored framework v1.1.2 RC2

From this patch directory, on Windows:

```cmd
python install_to_framework.py ^
  --framework "C:\workspace\projects\SST-Workbench\06_templates\SST_Falsifier_Framework\SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV" ^
  --workbench "C:\workspace\projects\SST-Workbench" ^
  --catalog-id A080
```

This **fails closed** if `A080` appears in current `family_hierarchy.json` or `catalog_index.json`, or destination exists. It never overwrites older falsifiers or changes the framework. It retains the generated standalone framework runtime. If your actual RC2 folder uses a different name, use its real path, but `RELEASE_INFO.json` must state the exact RC2 identity.

Then from installed `...\A080-v0.1.0`:

```cmd
python -m pytest -q tests_a080
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd ATLAS_VERIFY
run_all.cmd FREEZE
run_all.cmd BASIC
run_all.cmd FULL
run_all.cmd CERTIFY
```

`ATLAS_VERIFY` may block if local pinned E010-v0.4.0 bridge/ZIP is missing. `FULL` is computationally substantial (7 cases, two 3D Euler trajectories each, 128^3 grid). A 1-of-3 backend run returns exit code 3 as designed, with diagnostic reports and blind ZIP only: **not scientific certification**. Do not bypass error codes or use the framework's unrelated synthetic Biot--Savart controls as a surrogate science backend.

### Validation protocol still required

`configs/verification_plan.json`: spatial grids 112,128,160; time-step halving at fixed final time; alternative finite-core and box sizes; held-out perturbation modes/amplitudes and independent scientific native implementation. These are preregistered planned runs, not claimed completed. `FULL` does **not** automatically execute all these further independent sweeps.

To execute and archive the preregistered refinements (computationally expensive):

```cmd
python run_campaign.py --mode SPATIAL --config configs/full_protocol.json
python run_campaign.py --mode TEMPORAL --config configs/full_protocol.json
python run_campaign.py --mode PERTURB --config configs/full_protocol.json
```

Each creates immutable run directories and ZIP/SHA256 receipts. `run_campaign.py --mode FULL` executes all three groups sequentially. No scientific PASS is issued because a native independent solver, measured physical post-projection winding and knot reconstruction are still missing.

### Numerical interpretation

Physical normalization: `R0=1`, `Gamma=1`, `rho=1`. Convert rate by `Gamma_SI/R0_SI^2` to s^-1. No separate chosen SST constant is silently inserted. If assigning `R0=r_c` and `Gamma=2*pi*r_c*|v_swirl|`, record a new SI-normalized study before using physical-scale claims.

### Source references

- V. P. Ruban (2018), *Long-lived quantum vortex knots*, JETP Letters 107, DOI: https://doi.org/10.1134/S0021364018050120
- H. K. Moffatt (1969), *The degree of knottedness of tangled vortex lines*, Journal of Fluid Mechanics 35, 117–129, DOI: https://doi.org/10.1017/S0022112069000991
- B. Turkington (1989), *Vortex rings with swirl: Axisymmetric solutions of the Euler equations with nonzero helicity*, SIAM J. Math. Anal. 20, 57–73, DOI: https://doi.org/10.1137/0520005
