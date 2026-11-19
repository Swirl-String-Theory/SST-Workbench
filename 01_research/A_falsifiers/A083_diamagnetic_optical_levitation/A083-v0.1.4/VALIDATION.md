# A083-v0.1.4 validation record

- Embedded immutable SST Framework 1.1.2 manifest verified: 165/165 source files.
- Physics kernels: Python magnetostatics and C++17 source unchanged from v0.1.3. SYCL native source differs only in version comment.
- 23/23 local unit tests PASS, including missing-GPU/incorrect-identity and synthetic gate-decision controls.
- Standalone Python reference: 9/9 numeric tests PASS; synthetic equilibrium 0.5422949532966231 mm.
- Standalone compiled GNU C++17: relative field L2=5.775448543955986e-16, equilibrium relative difference 9.076753956793353e-14; CPU parity PASS.
- Local official Framework FREEZE PASS, FULL exit 3 correctly BLOCKED with only Python scientific execution.
- Local `GATE_PRECHECK` and official `AUTO_BACKEND_MATRIX` both executed Python; G5/G6/G10 UNRESOLVED on this hardware, as designed.
- Host lacks Intel Arc hardware; native Intel SYCL DD32 compilation/execution NOT_RUN. On user's Arc A770, G5/G6/G10 must be independently reviewed from official blind ledger and hash-bound evidence.
- G3 held-out experimental comparison and G8 independently derived SST constitutive closure UNRESOLVED.
- Current PDF is a ReportLab visual-diagnostic export; app_07 GUI runtime was not invoked.
- Framework release metadata may contain legacy `1.1.0` fields; byte-verified pinned runtime is 1.1.2. Do not silently edit signed runtime files.
