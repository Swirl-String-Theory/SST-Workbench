# Validation - A083-v0.2.0
- Experimental data: NOT_PROVIDED
- SST constitutive closure: NOT_EVALUABLE
- Python finite-volume heat + 6DOF model: implementation subject to tests
- Standalone C++17 thermal+force+motion parity: executed on development host; see results package
- Native pybind C++ thermodynamics: source included; target Windows compilation pending
- Intel Arc SYCL DD32 thermodynamics: source included; device compilation/execution pending
- Framework G5/G6/G10 must be determined by a real `FULL` on the target Windows hardware
- No claim that this model is fully rotationally stable; yaw Hessian eigenvalue negative
