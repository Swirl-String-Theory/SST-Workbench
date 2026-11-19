# SST–EM Leapfrogging v0.1.0 — exploratory benchmark

**Not a certified SST falsifier, not a complete Euler solver, and not a derivation of electromagnetism.** This package supplies a small reproducible CPU-only geometric benchmark and a mathematically decisive negative control against the *specific local* field mapping `B=kappa*omega, E=-kappa*v×omega`.

## Reproduce

Windows: `run.cmd`. Linux/macOS: `bash run.sh`. Requires Python 3.10+ and NumPy. Smoke tests use standard library `unittest`. Two runs compare `shift=0` with `shift=L/40` (the configuration described in the APS Gallery of Fluid Motion paper). Outputs in `outputs`: per-run CSV, final geometries as NumPy arrays, combined JSON. This distribution also includes executed `RESULTS.md`, a short-time trace plot, and optional `python src/convergence.py outputs` sensitivity scan. `VALIDATION_LANES.json` records independent lane statuses.

## Physical and numerical assumptions

- `x(z)=[R cos(2πz/L+phase), R sin(2πz/L+phase), z]`, two equal-circulation helices with initial phase separation π.
- `L=π`, `R=1`, regularization `a=0.1`, axial shift `Δz=L/40`; values dimensionless (same geometrical scales as APS 2020).
- Fixed computational points advected by fourth-order Runge–Kutta and Rosenhead–Moore smoothed Biot–Savart kernel, periodic filament geometry, truncated periodic z images `-M...M`. Truncation error, far-image contributions, core profile error, discretization error, and time step error all need quantification before scientific claims.
- `gamma=1` is a *nondimensional illustrative value*, not the SST canonical `Γ_0`. The simulated strands are not calibrated physical electron models.
- Axial shift `L/40` is represented as a phase offset `-2π/40` in the second helix at common sampling heights z. This is equivalent for infinite perfect helices, but it does not reconstruct all initial physical tracer configurations in the original video.
- A short trajectory is **not** evidence of leapfrogging period or stable long-time recurrence. Compare phase/amplitude traces after sufficient duration, resolution and image convergence. Do not interpret apparent recurrent oscillation without these checks.

## Verified analytic negative controls: local EM mapping

Let `omega=curl(v)`, `B=kappa omega`, `E=-v×B` for smooth incompressible Euler solutions.

1. `div(B)=0` and `partial_t B+curl(E)=0` follow exactly.
2. `E·B=0` at all points, contradicting generic Maxwell solutions where `E·B` need not vanish.
3. `|E|/|B|=|v_perp|`, whereas radiation in vacuum needs `|E|/|B|=c`.
4. If `omega` has compact support then E and B vanish outside it; Coulomb / dipole far fields are excluded by this particular *local* mapping.
5. For decaying fields, `Q=epsilon_0 integral div(E) d^3 x=0`. The local map cannot assign nonzero total isolated electron charge. Its charge density may be locally nonzero but must integrate to zero.
6. Linearized unforced incompressible Euler around homogeneous rest has no propagating vortex-wave branch. Around uniform `U`, vorticity modes are convected with `Omega=U·k`, not the isotropic vacuum Maxwell dispersion `Omega=±c|k|`.

These negative controls refute *only the naive local mapping*. They do not refute every possible nonlocal SST-to-Maxwell field map or additional microstructured background models.

## Gate specification

| Gate | Meaning | This release |
| --- | --- | --- |
| G00 | Source and canonical provenance, input hashes | PARTIAL (config hashed, external framework not mounted) |
| G01 | Geometric initial conditions and kernel smoke tests | TESTED_CPU (unit tests; not Euler validation) |
| G02 | Shift/no-shift trajectory, phase/amplitude diagnostics | EXPLORATORY_CPU |
| G03 | Grid/time/periodic-image convergence | NOT_RUN |
| G04 | Independent full finite-core Euler trajectory generator v0.4.0 | NOT_CONNECTED |
| G05 | Canonical Framework v1.1.2 qualification | NOT_CONNECTED |
| G06 | Matched independent Intel Arc / NVIDIA CUDA validation | NOT_RUN |
| G07 | Maxwell homogeneous identities for local candidate | PROVED_ANALYTICALLY; numerical manufactured field smoke test |
| G08 | Maxwell Ampère/Gauss closure with independently defined charge/current | FAIL_LOCAL_MAPPING / UNRESOLVED_GENERAL |
| G09 | EM transverse modes and omega=ck with c derived blind | FAIL_HOMOGENEOUS_REST_EULER / UNRESOLVED_BACKGROUND |
| G10 | Robust Ruban Trefoil with independent seed verification | NOT_CONNECTED |
| G11 | Falsifiable radiation and charge observables | NOT_RUN |

**Certification stop condition:** Never promote G02 or G07 to an electromagnetic PASS. Reject an EM claim unless G08, G09, and G11 pass with no constants reused from target EM observables (constant-blind testing). Reject a vortex stability claim until G03–G06 and G10 pass. An unexecuted backend may never be marked PASS.

## Integration contract (proposed, not implemented)

The external SST-Workbench pipeline should supply **actual** Euler vorticity and velocity fields, finite-core profile, measured energies/helicities, Ruban seed coordinates, topology IDs, run manifests and SHA256 files. The two validation lanes must produce independent outputs with matched seeds and tolerances. This source distribution does not include the Canonical Framework, Euler generator, PDF Visualizer, or Ruban seed; no substitutions of versions or invented adapters have been made.

## Sources

- O. Velasco Fuentes and A. C. Espinosa Ramirez (2020), *Leapfrogging Helical Vortices*, APS Gallery of Fluid Motion, DOI: 10.1103/APS.DFD.2020.GFM.V0046.
- N. Hietala, R. Hänninen, H. Salman, C. F. Barenghi (2016), *Leapfrogging Kelvin waves*, Physical Review Fluids 1, 084501, DOI: 10.1103/PhysRevFluids.1.084501.
- J. Dávila, M. del Pino, M. Musso, J. Wei (2024), *Leapfrogging vortex rings for the three-dimensional incompressible Euler equations*, Communications on Pure and Applied Mathematics, DOI: 10.1002/cpa.22199.
- H. K. Moffatt (1977), *Two Lectures on Hydromagnetic Dynamo Theory*, Gordon and Breach (book chapter), https://www.damtp.cam.ac.uk/user/hkm2/PDFs/Moffatt_1977_GordonandBreach_Slogfdatohdt_149.pdf.
