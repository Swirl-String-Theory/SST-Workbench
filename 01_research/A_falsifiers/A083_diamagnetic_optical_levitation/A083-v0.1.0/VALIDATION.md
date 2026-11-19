# A083 v0.1.0 qualification record (2026-11-08)

* Framework release source integrity: PASS (verified original RC2 archive and 163 manifest source files); freeze attestation: CANONICAL_FROZEN for technical numerical integration only.
* Embedded runtime snapshot: 165 exact hashes checked.
* Framework FREEZE: PASS. Framework FULL: exit 3 expected because fewer than two genuinely certified scientific backends.
* Framework G0,G1,G2: PASS for protocol, synthetic input and numeric control respectively. G3/G8/G10: UNRESOLVED. G9: DEFERRED. Other gates not applicable by v0.1.0 profile.
* Local Python unit tests: 6/6 PASS. Synthetic numerical subchecks: 9/9 PASS.
* Independent compiled C++17 CPU reference: PASS_CPU_NUMERICAL_DIAGNOSTIC. Relative equilibrium-height difference against Python ~9.08e-14. This is not an official Framework native C++/pybind11 G10 PASS.
* GPU NVIDIA CUDA: attempted, unavailable on this host, exit 3; NOT_RUN, NEVER PASS. Intel Arc DD32: NOT_IMPLEMENTED.
* Synthetic input, NOT experimental: equilibrium z ~= 0.542295 mm, kx ~= ky ~= 9.8387449e-4 N/m, positive translational curvature. Tilt, dynamics and finite-thickness quadrature: not certified.
* Surface quadrature last step relative ~9.12e-7; plate quadrature last step relative ~3.08e-7. This is observed step agreement, not proven global error bound.
* B pole inversion and magnetic potential invariance: numeric zero relative discrepancy; normalized external div(B) residual ~8.6e-7.
* Independent SST force closure: missing; physical SST claim NOT_EVALUABLE. No real measurements or laser thermal control.
* Visualization: 4-page locally generated ReportLab PDF and Framework LaTeX PDF; app_07 PDF GUI was NOT invoked because its executable runtime was not available in connected Drive.

# Next required gates

1. Copy to Windows Workbench and verify same source file hashes. Run dedicated CUDA FP64 or implement Intel DD32 native GPU scientific kernel.
2. Integrate genuine GPU evidence into Framework's native 2-of-3 science backend contract.
3. Validate finite plate z-thickness, rotation and magnet field metrology before claiming full levitation stability.
4. For v0.2.0 measure temperature-dependent susceptibilities and optical response with air-flow controls.
5. For v0.3.0 preregister independent SST closure before blind experiment target comparison.
