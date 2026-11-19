# A080-v0.3.1 — native C++ scientific test status

- Exact framework: user-uploaded v1.1.2 package, embedded locally; runtime bytes unchanged from v0.2.0.
- Engine: native C++17 pybind11 IEEE binary64, bundled original radix-2 complex FFT, 2/3 spectral truncation, RK4, periodic 3D Euler, no forcing/viscosity.
- `BACKEND_PREFLIGHT` still only establishes compilation; a valid CPP science record requires executed full C++ kernel and exact compiled `.pyd/.so` hash under framework `AUTO_BACKEND_MATRIX.json`.
- Python numerical solver never runs for FULL/CERTIFY. Python BASIC parity is opt-in only.
- Local Linux gcc13/14 manual native science compile and N=16,N=32 Python/C++ parity: initial energy and helicity relative/absolute differences around 1e-14; growth slopes within ~1.2e-12 normalized time units. Not a Windows or FULL benchmark.
- Physical certification: UNRESOLVED; no complete spatial, temporal, core, box, winding, topology and held-out perturbation gates; no FULL 2-of-3 science execution.
- Windows native build and target hardware integration: NOT_RUN on user machine in this version. Must be tested locally.
- The uploaded framework's internal RELEASE_INFO.json declares `canonical_frozen:false` even though the filename says CANONICAL_FROZEN; byte evidence preserved.

- Native per-case audit callback writes each completed n to an exclusive-create JSON receipt. Not a run-resumption mechanism.

## v0.3.1 GPU patch
- New independent implementation of pseudo-spectral time integration: `experiment/euler_gpu.py` on torch XPU/CUDA.
- Explicit Intel FP32 SCREENING ONLY; native DD32 not claimed. No CPU fallback.
- GPU hardware tests must run on Windows Intel Arc and remain NOT_RUN in host validation; torch CPU numeric tests are NOT GPU evidence.
- Pending scientific gates unchanged: G2--G9 UNRESOLVED; no stable trefoil established.
