# A083-v0.3.0 — Validation and qualifications

- Status: EXPERIMENTAL_PROTOCOL_READY; no real measurement.
- Baseline scientific equations copied from v0.2.0; laser, heat and six-DOF linear reference unchanged.
- Independent metrology/calibration, sealed prediction and heldout score logic added.
- Python regression tests: 39/39 PASS in development Linux environment (including purely synthetic fixtures).
- Existing numerical synthetic control: z0=0.543040008686 mm, max delta T=0.896878601 K, unstable yaw stiffness.
- Framework v1.1.2 embedded runtime integrity PASS. Formal FREEZE PASS with bundle SHA-256 775b06bf140f05f73f2c8f1071c3351180b0f9eebab5d62dea2ad12743197cb1.
- Framework FULL returned 3 (EXPECTED: GPU hardware not run in this environment); 13-page blind Framework PDF and valid blind ZIP generated.
- G0/G1/G2 PASS synthetic controls; G3/G8 and G5/G6/G10 UNRESOLVED in development run, G9 DEFERRED.
- New real calibration, external timestamp witness, independent uncertainty audit, target trajectory data: NOT_PROVIDED.
- C++/Intel Arc native thermomagnetic kernels inherited from v0.2.0; NOT recompiled or executed on current host; prior user Windows evidence is historical, not v0.3.0 hardware admission.
- Calibration-stage statistical tests check self-attested metrology only. A numerical score is NOT an automatic G3 PASS.
- The experiment prediction assumes fixed plate-frame beam and 80ms small-angle dynamics; air-flow, nonlinearity, ray/plate feedback and yaw stability remain open.
- The PDF visualizer-style report uses ReportLab, not the separate app_07 executable.
