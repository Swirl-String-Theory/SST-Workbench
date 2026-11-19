# A083-v0.1.3 — validation and outstanding steps

- Technical framework: v1.1.2 source snapshot 165/165 hashes verified.
- Source contract includes five exact A083 local sources; their provenance manifest was checked as present during FULL.
- Python tests: 15/15 PASS in the build host.
- Synthetic reference checks: 9/9 PASS in the build host.
- Independent standalone C++17 CPU comparison: PASS via GNU g++; field relative L2 5.77545e-16; equilibrium z relative error 9.07675e-14.
- Static equilibrium: 0.5422949532966231 mm on the explicitly synthetic baseline.
- Protocol FREEZE: PASS, uniquely frozen for this version.
- Framework FULL: executed; exit 3 (expected, one officially verified scientific backend).
- Framework G10: UNRESOLVED until native SYCL Intel device executes.
- Framework py science: ACTUALLY_EXECUTED; framework cpp/gpu: NOT_EXECUTED on build host.
- Intel Arc SYCL DD32 custom source is provided but NOT_COMPILED/NOT_RUN on hardware in this build host; must be tested on Windows Intel Arc A770.
- NVIDIA native CUDA science: NOT IMPLEMENTED for Framework G10 here; historical Torch route remains standalone screening only.
- Independent SST closure, measurements, thermal laser actuation, tilt stability: NOT_EVALUATED.
- PDF Visualizer is a locally generated ReportLab-style diagnostic; existing app_07 GUI not executed.

## Target machine acceptance order
1. `install_requirements.cmd`
2. `run_a083_reference.cmd`
3. `run_a083_cpp_reference.cmd`
4. `run_all.cmd BACKEND_PREFLIGHT`
5. `run_all.cmd FREEZE`
6. `run_all.cmd FULL`
7. `run_a083_visualizer.cmd`

Do not promote any missing native/gpu execution to PASS. Avoid changing frozen protocol/source after the first user Windows run; release a new version if a compiler/algorithm fix is needed.
