# A083-v0.1.1 validation ledger

## Scientific scope
No change to magnetostatics equations, synthetic `configs/baseline.json`, or reference numerics. Older v0.1.0 numerical results are historical only.

## Release gates
- Embedded Framework 165/165 SHA-256 inventory: verified on packaging host.
- Python unit tests: 9/9 PASS on packaging host; synthetic baseline: 9/9 internal diagnostics PASS. Windows repeat PENDING.
- Independent C++17: compiled and executed on Linux g++; sample-field relative L2 5.7754e-16 and equilibrium relative error 9.0768e-14. Windows MSVC route NOT_RUN.
- Local four-page PDF diagnostic: generated and rendered/inspected on packaging host; Framework gate ledger absent -> NOT_RUN.
- Actual Intel Arc SYCL DD32: NOT_IMPLEMENTED for A083.
- Actual NVIDIA CUDA FP64: NOT_RUN.
- Framework `FULL` 2-category certification: BLOCKED until genuinely executed required implementations.
- SST independent constitutive closure: NOT_EVALUABLE.
- Real levitation and optical experiments: NOT_PROVIDED.
