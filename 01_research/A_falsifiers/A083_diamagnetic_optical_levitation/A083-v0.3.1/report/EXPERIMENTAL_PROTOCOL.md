# A083-v0.3.1: preregistered real-world test

**H0 (Maxwell/material):** independent $\chi(T)$, $A$, and $\mathbf B$ calibrations predict short-time optical graphite motion in 2x2 alternating-polarity array, with laser/sham/airflow controls. **H1 (SST):** no independent closure exists, hence NOT_EVALUABLE.

No measured data distributed. Independent calibration must occur without viewing outcomes. Primary endpoints: translational $x,y,z$ and roll/pitch/yaw at four published times (20, 40, 60, 80 ms). Point estimates require a fixed, source-hashed calibration and a preregistered trial design. Validation must test laser vs dark-sham, fan-sham and independent anemometry in randomized blocks.

Mandatory conditions before scoring: externally timestamped SHA256 prediction commitment, specimen identity, independent calibration and camera families, verified measurement uncertainty and propagation of calibration/model uncertainty, no unverified label revealing. 99% generalized chi-square can screen H0 but not SST. Prevent overstatement: six-dimensional yaw mode in the reference is unstable; only short-time small-angle forecasts are admissible. The assumption that the laser footprint stays attached to the graphite must be measured or constrained. Dynamic laser/airflow forces not modeled, so significant nuisance responses block admission.

Numeric kernels Python FP64 / C++17 FP64 / Intel Arc DD32 retain v0.2.0 synthetic backend parity. That is not automatic empirical G3 certification. All unexecuted hardware gates remain UNRESOLVED. The real calibration sources must be separately hashed when admitted. No reveal until strict Framework policy allows it.
