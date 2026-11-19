# Independent measurement intake — A083-v0.3.1

**All files are deliberately empty/unqualified. Do not substitute demonstration parameters for real measured values.**

- `chi_vs_temperature.csv`: >=4 readings, >=6 K temperature span; dimensionless chi, 1-sigma uncertainty, real specimen and run IDs. Absolute temperatures in K.
- `optical_power.csv`: >=3 independent power-balance readings, with W incident/reflected/transmitted plus instrument 1-sigma uncertainties. Absorptance A = 1 - (R+T)/I; add a thermal-loss and scattering systematic in your uncertainty budget if needed.
- `field_map.csv`: measured 3D B vector above magnet faces, in tesla; >=12 spatial `fit` points and >=8 *distinct* `validation` points. Only the common Br remanence scale is fitted; no free geometry or trajectory parameter. The numerical field map is calibrated against a fixed finite cuboid geometry from baseline; record independently measured magnet dimensions.
- `metrology.json`: independent source, method, positive value and 1-sigma uncertainty per heat capacity, thermal conductivity, heat loss, damping, beam radius, laser power, density, geometry and ambient temperature. No parameter may be fitted from heldout trajectories. These coefficients are required, not defaults.
- `trial_design.csv`: randomized *public stimuli only* (not observed trajectories). >=3 distinct trial IDs for laser, dark_sham, fan_sham. 0<=on<off<=80 ms; experimental outputs at exact 20, 40, 60, 80 ms. Plate-fixed laser spot is an explicit approximation. Fan control must use laser_power=0.
- `heldout_trajectories.csv`: real measured changes relative to cold baseline, in metres and radians, each of six camera channels plus independent standard errors and measured air speed. NO data belongs here before the prediction has been committed and independently timestamped. Different measurement/calibration independence families required.
- `study_manifest.json`: independent specimen, randomization, camera temporal AR(1) correlation (0<=rho<.95) estimated from dark runs, per-channel conservative model floor including independently propagated calibration uncertainty, maximum air-speed acceptance, fan-sham displacement cutoff, and independent witness attestation.

## Gate semantics

C01 chi fit: fail if temperature span <6 K, WLS reduced chi-square >4, chi0 >=0 or |chi0| >0.01.
C02 optical fit: fail if powers invalid or reading spread >0.08.
C03 magnetic field map: fail if fitted Br<=0, heldout mean normalized square >9 or largest residual >6 sigma.
C04 independent material/geometry/damping and challenge design: missing input -> BLOCKED.
C05 sha256 prediction commitment must be externalized with timestamp *before* heldout trajectories are ingested. Local timestamps are not trusted third-party evidence.
C06 score: generalized chi-square with per-trial AR(1) camera covariance and independent model floors; 99% global reference quantile. Fan-sham response outside prior tolerance -> CONFOUNDED. The code does NOT claim an automatically statistically certified chi-square law for arbitrary residuals, or propagate all calibration covariance itself.

**Important:** `calibration_uncertainty_propagated=true` is a *self-attestation* requiring a separately preserved uncertainty-propagation report. Without an independently audited covariance and witnessed precommitment, G3 stays UNRESOLVED regardless of a low numerical score. This implementation evaluates standard electromagnetic H0 only, not an SST prediction.

Record instrument models, calibration certificates, trial randomization, timing jitter, spatial alignment, background airflow and raw camera frames in the evidence archive. Do not use `SST` constants as fitted substitutes for measured magnetic or material parameters.

## External literature layer (v0.3.1)
Five source families are audited by `run_a083_literature.cmd` and `experimental/literature/metrology_crosswalk.json`. These cannot be substituted into the specimen-specific intake. The original C01-C06 gates remain strict.
