# A082-v0.2.0 - Quark Substructure & Horn-Torus Scale

**STATUS: DEVELOPMENT / NO VALIDATED QUARK SCATTERING CLAIM.** A082 is a provisional Workbench catalog identifier pending a check of the *current local* `family_hierarchy.json` and `catalog_index.json`. This is a new release; it does not edit A082-v0.1.0.

## Precisely what is tested

- H1: hadronic-scale horn-torus-like **environment**, nominal outer extent 1e-15 m.
- H2: knot/finite-core structure; pinned Ruban trefoil is a **calibration geometry**, not automatically quark 5_2/6_1.
- H3: an **independent** putative localized interaction response (currently no derived gauge coupling).
- H4: comparison with collider quark-substructure constraints, blocked until H3 has a derivation.

The `G1 PASS` in this release means the hypotheses are separated *as logical model objects*. It does **not** mean an exact `R=a` horn is a smooth material tube or that a canonical radius `r_c=1.40897017e-15 m` fits inside a `1e-15 m` envelope; both specific interpretations fail. They do not refute a separate environment and localized interaction field.

## Sources

- Canonical Framework v1.1.2: **embedded immutable original runtime**, source SHA-256 verification at startup. Its release metadata retains historical RC2 labels; external freeze attestation controls authority.
- Euler Trajectory Generator v0.4.0: original source-locked `euler_v0_4_0/adapters.py` requiring pinned A075 `experiment/euler3d.py` and `experiment/ruban.py` plus primary Ruban seed. The program **does not silently replace** source drift or missing seed with a synthetic trefoil.
- Backend 1: Python + NumPy/SciPy **full-field periodic spectral Euler** RK4 and passive centreline tracer.
- Backend 2: independently written torch FP64/complex128 **full-field spectral Euler** RK4, requiring real NVIDIA CUDA or Intel Arc XPU and native complex128 FFT. Device preflight and full execution are mandatory. No CPU-only torch or FP32 fallback is counted.
- Analytical ring and synthetic T(2,3) trefoil are *proxy and quadrature controls only*, not the Ruban Euler seed.

## Windows installation

Unpack **only** to the new version folder:

```
C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A082_quark_substructure_horn_torus\A082-v0.2.0
```

From that folder:

```bat
python -m pip install -r requirements.txt
python -m pytest -q tests
run_all.cmd --gpu off
```

To perform the source-pinned Ruban/Euler temporal, spatial, core and perturbation campaign:

```bat
set SST_A075_ROOT=C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.x.y
run_all.cmd --profile pilot --gpu off
```

**Do not point this to an arbitrary newer A075 source:** exact hashes are mandatory; a mismatch is a legitimate source gate block. The only accepted source has `experiment/euler3d.py` and `experiment/ruban.py` with original pinned hashes plus `inputs/ruban_t23/<rb.PRIMARY>`.

For independent GPU Euler and matched-grid comparison:

```bat
run_gpu.cmd --a075-root "C:\...\A075-v0.x.y" --gpu-device cuda --profile smoke
```

Use `--gpu-device xpu` for Intel Arc with supported *native FP64/complex128 FFT*. If Arc rejects double-complex FFT, G5/G6 stay NOT_RUN_PREREQUISITE; **DD32 tracer compensation is not a replacement for native FP64 Euler spectral dynamics**. An accelerator-capable torch install is required separately. GPU required mode returns exit code 3 if missing. `--strict` returns 4 if any physical gate remains unqualified. The smoke profile is intentionally low resolution; a valid run is not a material finite-core result.

## G4 numerical and physical gates

1. Spatial ladder (smoke 16/24/32; pilot 32/48/64; qualification 390/468/546) with fixed final time.
2. Temporal ladder at constant N and fixed final time with dt, dt/2, dt/4.
3. Core-profile sensitivity 0.8, 1.0, 1.2 with stated **different initial conditions**; this is NOT a convergence limit.
4. Small initial perturbations 0, 0.005, 0.02 in divergence-free spectral field.
5. Energy, helicity, enstrophy, divergence; passive marker length and segment distribution, curvature proxy, non-rigid deformation.

All Euler field evolutions are periodic/regularized. This **does not certify** a material tube, circulation across advected tube cross-sections, knot isotopy, local kinematics of a quark, free-space boundary conditions, or sustained nonlinear stability. The qualifying `N_min=390` estimates 4 *spectrally effective* grid points per **small Ruban radius 77/500** (with L=10 and 2/3 de-aliasing); full qualification exceeds default 8 GiB memory gate and is **not** automatically run.

## G7 mathematical candidate

Test the prescribed continuity current `J_q = rho_q v` for a passive charged scalar in incompressible inviscid flow. The analytic-shear test verifies `partial_t rho_q + div J_q=0` and total-charge conservation in SI units. It does **not** derive `rho_q` from Euler vorticity, SU(3) color, SU(2)xU(1) electroweak coupling, spinor content, or a collider amplitude.

`INTERACTION_MIXTURE_SENSITIVITY.json` quantifies the non-identifiability of an arbitrary local/envelope density mixing parameter; it **must never** be used as a blind post-hoc fit. A Gaussian suppression of F(q) at high q is not experimental evidence of pointlike quarks.

## Reproducibility / outputs

`run_all.cmd` creates a unique non-overwriting run under `./Quark_Substructure_Horn_Torus_v0.2.0-outputs/<timestamp>/`, a matching `../A082-v0.2.0_<timestamp>_FALSIFIER_REPORT.pdf`, plus `../Quark_Substructure_Horn_Torus_v0.2.0-outputs_<timestamp>.zip` and `.sha256` with scientific gate/source/output manifests. The same external sources are never modified. The ordinary run is **not blinded** and includes no private reveal keys. The Framework's independent `run_instance.py FREEZE/BASIC` is an additional stricter admission workflow, not retroactively passed by `run_all.cmd`.

## Decision rule

**G8 remains UNRESOLVED** until all of the following are independent: a derived gauge-consistent interaction current, matched-grid CPU/GPU parity, full finite-core/materality/convergence, physical form-factor mapping, and a collider likelihood. In particular a `G7` continuity-control residual of zero is a mathematics PASS only, never a `G7` quark-physics PASS.

## Non-destructive installation from ZIP

The archive contains a family-level `FAMILY.yaml` template and version folder; **do not merge/unzip directly over your existing Workbench folder**, as this could overwrite existing family metadata. Extract the ZIP into a temporary folder, inspect the current catalog assignment, and run the top-level `INSTALL_SAFE.cmd --dry-run`, then `INSTALL_SAFE.cmd` to copy **only** the new version into the existing A082 family. The installer refuses existing versions and A082 family path collisions; it preserves existing family YAML content, appends only `A082-v0.2.0`, and never edits repository catalog registries.

## Framework source-freeze audit (separate from ordinary run)

Only in a **trusted extracted local copy** of the release:

```bat
python initialize_local_private.py
python run_instance.py FREEZE
python run_instance.py BASIC
```

The private reveal nonce/key and full private commitments stay local and **must never be uploaded with BLIND archives**. FREEZE is a software/protocol step; it is not physical certification. BASIC is **expected to block** until Framework's independently attested native science backends exist; the independent Torch GPU Euler path exposed through `run_gpu.cmd` does not retroactively satisfy the native 2-of-3 interface.
