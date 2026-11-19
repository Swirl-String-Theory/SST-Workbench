# A083-v0.3.1 — Experimental Photothermal Validation

**Development / experiment-ready protocol. No real graphite measurements are included.** This is an independent experimental extension of numerically qualified A083-v0.2.0; the Maxwell/material equations and computational reference controls are retained. There is no independent SST closure (G8 `UNRESOLVED`).

## Windows setup
Extract the SOURCE and OWNER_PRIVATE ZIP into `01_research\A_falsifiers\` preserving the `A083_diamagnetic_optical_levitation/A083-v0.3.1/` directory. Do **not** replace v0.2.0. From a fresh CMD in v0.3.1:

```bat
install_requirements.cmd
run_a083_reference.cmd
run_a083_photothermal.cmd
run_a083_cpp_photothermal.cmd
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd FREEZE
run_all.cmd FULL
run_a083_visualizer.cmd
```

The existing GPU science route uses Intel Arc A770 SYCL DD32; a GPU preflight probe does not count as science execution. The old synthetic G5/G6/G10 controls must not be confused with empirical G3. `FULL` will report G3 UNRESOLVED in absence of independent measurements.

## Experimental data workflow (required order)

1. **Preregister** the `science_contract.json`, independent metrology methods and held-out scoring protocol. Run `run_all.cmd FREEZE` before accessing held-out targets. Store the freeze receipt externally.
2. Fill **only real independent calibration files** as documented in `experimental/README_DATA.md`; do not copy or modify examples into evidence. Keep `experimental/intake/heldout_trajectories.csv` empty and separate while predicting.
3. Run `run_a083_calibrate.cmd`. The independent χ(T), optical power-balance and magnetic-map regressions produce `CALIBRATION.json` plus SHA-256 receipt. Inputs must pass held-out field-map checks.
4. Create the independent randomized public `trial_design.csv`, including >=3 repeats each for laser, dark sham and fan sham. Run `run_a083_predict.cmd` (NO held-out trajectory file is read). Preserve `PREDICTION_COMMITMENT.json` with an **external trusted timestamp/witness** before measuring or inspecting trajectories.
5. After an independent lab controls randomization, camera/airflow controls and covariance estimation, import the sealed held-out trajectories and run `run_a083_score.cmd`. **Numerical H0 scores are not an automatic Framework G3 PASS**, and failure of standard Maxwell H0 is not evidence for SST H1. Formal G3 acceptance requires separately audited genuine data, covariance propagation and external timestamp proof.
6. Keep the old runs immutable. Any change to model equations or preregistered acceptance criteria requires a new version.

## Experimental data intake

`experimental/intake/chi_vs_temperature.csv`, `optical_power.csv`, `field_map.csv`, `metrology.json`, `trial_design.csv`, `study_manifest.json`, `heldout_trajectories.csv`. Empty CSV headers and JSON nulls are deliberately unqualified. All SI values and uncertainties must come from real, independent instruments, with specimen and source identity.

**Required independent metrology:** χ∥/χ⊥ vs temperature; optical incident/reflected/transmitted powers; 3-component B-field survey; heat capacity, in-plane conductivity, heat-loss coefficient, damping, laser spot, geometry, density, temperature and laser power. Fit/calibration data cannot include trajectory outcomes.

**Scientific limits:** the v0.2.0 model uses a prescribed beam fixed in the plate frame, linear χ(T), short-time small-angle dynamics and a negative cold yaw stiffness. It excludes convection/photophoresis; sham and airflow controls prevent mislabeling air motion as magnetics. Real science requires measured uncertainty covariance and laser/plate motion feedback or a restricted motion regime. `app_07` executable integration is not asserted: PDF diagnostics here use ReportLab.

Additional documentation: `experimental/README_DATA.md` and `report/EXPERIMENTAL_PROTOCOL.md`. All experimental output folders reside **outside** versioned source in `A083-v0.3.1-outputs/experimental/<study-id>/`.

## v0.3.1: External Literature Calibration (strictly separated)

All v0.3.0 equations, native kernels, conventional experimental intake and strict `run_a083_calibrate.cmd`, `run_a083_predict.cmd`, `run_a083_score.cmd` are retained. Their real-data admission gates are not loosened.

Run `run_a083_literature.cmd` after installation. It verifies the five-source JSON registry, the seven **published printed** Horta Reis SQUID rows and produces a *partial, unweighted* one-component SI slope diagnostic plus a missing-data matrix. This does not provide independent tensor chi(T), calibrated optical absorptance, a 3D field map of the A083 magnets or original measurements of the same specimen. Thus the original `run_a083_calibrate.cmd` will **still BLOCK**, correctly.

Use `run_a083_literature_ingest.cmd SOURCE_ID path\to\file` to register user-obtained source data as a sha256-audited external receipt (no gates changed). For Dryad `.lvm` thermocouples a six-sensor summary is produced. `run_a083_fetch_source.cmd SOURCE_ID` is an optional network fetch of the permitted publication/landing target, not guaranteed to include usable raw values; the 253MB Dryad archive is never fetched automatically without an explicit `--allow-large` parameter.

The source-to-parameter mapping and limitations are in `experimental/literature/metrology_crosswalk.json` and `experimental/literature/sources.json`. Do not copy unrelated samples into `experimental/intake/` or mark them the same specimen.
