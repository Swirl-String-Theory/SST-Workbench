# v0.2.2 GUI Validation

## Source lineage

- Source: Euler3D_FreeSpace_Simulator_v0.2.1 (P1C patched branch).
- New GUI files: gui.py, gui_desktop.py, gui_vulkan.py, gui_mesh.py, gui_runtime.py, run_gui.cmd.
- Original GUI reference: 05_006_Blind_VortexSim_ArcA770.zip.
- Legacy physical kernel and steric barrier: **NOT IMPORTED**.

## Gates

| Validation | Status | Meaning |
|---|---|---|
| Source compileall | PASS | Python syntax checks |
| v0.2.1 + GUI regression pytest | 35/35 PASS | Pure geometry, GUI model, backend CPU worker |
| CPU FreeSpaceNumPy live Ruban micro-run | EXECUTED (1 step) | Full omega and u vector-snapshot output; projection change 12.35496%; no convergence |
| Windows Tkinter GUI launch | NOT_EXECUTED | No graphical desktop in build host |
| Windows Intel Arc Taichi Vulkan launch | NOT_EXECUTED | No compatible GPU / Taichi runtime in build host |
| Windows Intel Arc XPU Euler run from GUI | NOT_EXECUTED | Requires user XPU environment |
| Framework/Generator live preflight from GUI | NOT_EXECUTED | Requires local provider source tree |
| CPU/GPU matched-grid full-field parity | NOT_EXECUTED | Distinct later validation tranche |
| Spatial/time/core/box convergence | NOT_EXECUTED | Unresolved physical fidelity |
| Physical Euler/PKLSA certification | UNRESOLVED | No promotion from GUI functionality |

Geometry mesh is reference-only. The vorticity cloud uses actual solver fields; its reconstruction is not a material vortex tube. Full CPU FP64 and GPU FP32 snapshots are stored without implicit precision downcast.

- Provider input validation: fail-closed on one-archive invocation or incorrect A075 falsifier bundles. Windows live provider import still NOT_EXECUTED on this build host.
