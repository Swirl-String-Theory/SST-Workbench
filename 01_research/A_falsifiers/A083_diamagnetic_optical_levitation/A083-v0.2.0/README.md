# A083-v0.2.0 - Photothermal Optical Control

Numerically validated synthetic Maxwell/material experiment. NOT independent SST physics.

## Scientific model
2D finite-volume heat equation, prescribed Gaussian laser, local temperature-linear anisotropic susceptibility, magnetostatic energy derivative, six-DOF small-angle driven motion. Previous static A083-v0.1.4 finite cuboid field retained; this version adds transient physical equations and separate science execution. Synthetic material numbers are **not measurements**.

## Windows installation
Extract SOURCE.zip and OWNER_PRIVATE.zip alongside previous A083 versions; never overwrite v0.1.4. From A083-v0.2.0 directory:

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

On a real Intel Arc with oneAPI, use `run_a083_intel_arc.cmd`; full Framework mode uses scientific SYCL worker command 11. The project-level `.venv` is local; Intel GPU environment may be separate (`SST_PYTHON`). `FULL` on a host without GPU must not claim G6 PASS. G3 held-out experimental data and G8 SST closure remain unresolved.

### Gate scopes
G0/G1: source hash/provenance; G2: synthetic thermomagnetic numerical control; G5: independent pybind C++ CPU science; G6: real Intel Arc DD32 thermomagnetic kernel; G10: post-matrix backend execution+numerical agreement. Field coefficient grids are common static inputs: this new backend comparison does not independently rederive magnetostatics.

**Known limitation:** linearized yaw stiffness is negative in the illustrative geometry; do not claim fully stable six-degree-of-freedom levitation. Energy conservation applies to the **thermal subsystem**, not a closed electromagnetic/optical total-energy system. Laser footprint is fixed in the body frame (prescribed source), not live feedback.
