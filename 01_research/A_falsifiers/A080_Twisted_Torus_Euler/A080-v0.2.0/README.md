# A080-v0.2.0 - Twisted Torus Euler Growth Falsifier (self-contained)

**SCIENTIFIC STATUS: UNRESOLVED / DEVELOPMENT.** Built solely from the user-uploaded `SST_Falsifier_Framework_v1.1.2-CANONICAL_FROZEN(1).zip`, not from a network or a filesystem Workbench framework installation.

## What is inside

- `_sst_runtime/`: full embedded framework copied directly by its shipped `tools/new_falsifier.py`. `RUNTIME_SNAPSHOT_MANIFEST.json` verifies the exact runtime source bytes at every bootstrap; it will NOT fetch a framework elsewhere.
- `run_all.cmd`, `run_instance.py`, original framework manifests, contracts, gate plan, blind policy, 16-section scientific report.
- `experiment/euler_twist.py`: actual Python/NumPy Fourier-pseudospectral **3D incompressible inviscid unforced Euler** finite-core analytic Ruban T(2,3) initial-value model with seven integer pitch parameters n=-3,...,+3 and paired trajectories. Needs NumPy and SciPy.
- `experiment/backend_matrix.py`: genuine Python science only, C++/GPU marked not implemented (never falsified or counted). Framework's embedded generic native workers are *not* equivalent Euler science kernels.
- `configs/`, `run_campaign.py` and `run_science.py`: independent diagnostic campaigns and refinement plan. `tests_a080/`: science and embedded-runtime tests.

## Important note on supplied framework identity

The uploaded ZIP *filename* includes `CANONICAL_FROZEN`, but **the files inside it** are `SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV` with `RELEASE_INFO.json` containing `canonical_frozen:false`. The embedded source is left unchanged, source-manifest-verified. We do not relabel the scientific or runtime certification.

## Installation (no external framework path)

Extract this archive directly into `C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\`. The ZIP already contains the `A080_twisted_torus_euler_growth\A080-v0.2.0` hierarchy. Catalog entry A080 is **provisional**; verify local hierarchy/index before committing. It does not auto-edit your catalog.

```cmd
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_twisted_torus_euler_growth\A080-v0.2.0
python -m pip install -r requirements_a080.txt
python -m pip install pytest pybind11 reportlab
python verify_selfcontained.py
python -m pytest -q tests_a080
run_selftest.cmd
```

Python package dependencies must be installed locally, but the **framework source code** and the analytic geometry are part of this archive. No Google Drive, network atlas, or remotely installed template is used. `SST_PYTHON` can explicitly select an interpreter.

## Framework execution (after test, freeze only once)

```cmd
run_all.cmd BACKEND_PREFLIGHT
python -m pytest -q tests_a080
run_all.cmd FREEZE
run_all.cmd BASIC
run_all.cmd FULL
run_all.cmd CERTIFY
```

The framework will create unique timestamped output roots, PDFs and blind ZIP/SHA-256 output artifacts. The source's `ATLAS_VERIFY` is optional / atlas disabled, because this is a self-contained analytic-source study; the external E010 atlas must not be silently substituted. A full Euler study at N=128 is expensive; no all-grid convergence is implied by one `FULL`.

**Fail-closed:** the numerical science kernel exists only for Python. The mandated 2-of-3 genuine backend science executions are *not* available, so FULL/CERTIFY must not report scientific qualification (expected exit code 3). Native test/performance tools in embedded runtime are not Euler science backends. This is not a user setup failure.

## Refinement campaign

```cmd
python run_campaign.py --mode SPATIAL --config configs/full_protocol.json
python run_campaign.py --mode TEMPORAL --config configs/full_protocol.json
python run_campaign.py --mode PERTURB --config configs/full_protocol.json
```

Research hypotheses, equations, gates, source independence and limitations are in `science_contract.json` and `report/FALSIFIER_REPORT.tex`. This version does **not** establish exact integer winding after Hodge projection, held-out independent confirmation, circulation equality across n, finite-core convergence, knot isotopy, spatial convergence or hardware parity. No physics YES/NO claim is allowed.

## Export safety

`private/` contains local generated secrets and is **not** intended for any public release, blind result ZIP or Git commit. This archive is a personal internal working instance. Do not publicly distribute it without protecting/reinitializing private keys. Results, including signatures and raw observations, must be kept distinct from protocol source.

## Exact uploaded framework hash

`7430d12a2c0d4bcf24764e86f8ee89cdeb6001f413b40754e7b8f9086a4415ff` (`SST_Falsifier_Framework_v1.1.2-CANONICAL_FROZEN(1).zip`). See `INPUT_TEMPLATE_PROVENANCE.json`.
