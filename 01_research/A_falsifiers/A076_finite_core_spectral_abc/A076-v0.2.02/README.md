# A076 — Ruban / periodic-ring spectral bridge v0.2.0

**Scientific status: DEVELOPMENT / NOT YET EXECUTED ON WINDOWS.** A new v0.2.0
create-only version of the existing `A076_finite_core_spectral_abc` family.
Do **not** overwrite the already frozen A076-v0.1.0. The generator uses the
user's installed SST Falsifier Framework v1.1.0 RC2 and copies the complete
self-contained runtime into a new version folder.

## What this release actually tests

- **A/B ring:** retains byte-identical `experiment/cpp/native.cpp` spectral
  model from A076-v0.1.0 / selector v0.1.2.4 and the original q=2.47..2.59
  full scan with N=64/96/128/160/192. The independent `FULL` zoom scans a
  UNIQUE previously detected m=2 bracket for N=96,128,160,192 at dq=0.0025,
  adding 0.005 buffer on both sides. Uses brute-force full Jacobians, reports
  actual q intervals, not detector's interpolated 9-digit pseudo-precision.
- **Ruban T(2,3) model:** published B0=77/500=0.154, R0=1, delta=0.05,
  Gamma=2*pi, Lambda=1.4+0.5 ln(200); an analytic T(2,3) seed and six
  neighboring B0 controls. Regularized Biot-Savart + corrected binormal local
  induction are used for finite translation/rotation/tangent-clean residuals.
  In FULL, two Heun dt values reach the same physical numerical final time
  T=0.01 (short diagnostic ONLY). No Ruban lifetime or 3-D Euler closure claim.
- **Geometry link:** q_ring = ln(L/a) and B0=r0/R0 are NOT the same variable.
  For Ruban delta as a, q_ring=2.52 produces L/R0=0.62143 but the outer
  envelope diameter is 2.308. Conservative sufficient nonoverlap requires
  q_ring>3.83211 (using delta) or >4.88554 (using xi). Failure only means
  the sufficient *envelope* condition is not met; actual line intersections
  have NOT been tested.
- **C:** existing E010 PKLSA Universal Atlas Adapter v0.1.0 option unchanged.
  An analytic synthetic Ruban seed is NOT a provenance-verified E010 export,
  and does not count as independent provider or a qualified coupled hierarchy.
- **G11/G12/G13:** new bracket, geometric-admissibility, and static seed
  sanity gates. They cannot on their own promote B equilibrium or C hierarchy.

## Windows: install in the existing A076 family (create-only)

Extract this ZIP to e.g. Downloads, then in its extracted directory run:

```cmd
set "WB=C:\workspace\projects\SST-Workbench"
set "SST_WORKBENCH_ROOT=%WB%"
set "SST_PYTHON=%WB%\.venv\Scripts\python.exe"
set "FRAMEWORK=%WB%\06_templates\SST_Falsifier_Framework\SST_Falsifier_Framework_v1.1.0_RC2"
"%SST_PYTHON%" create_instance.py --framework "%FRAMEWORK%" --catalog-id A076 --version v0.2.0 --destination "%WB%\01_research\A_falsifiers\A076_finite_core_spectral_abc\A076-v0.2.0"
cd /d "%WB%\01_research\A_falsifiers\A076_finite_core_spectral_abc\A076-v0.2.0"
set "PYTHONPATH=%CD%\experiment;%PYTHONPATH%"
python -m experiment.finite_core_spectral.build_ext_if_needed --force --strict
python -m experiment.finite_core_spectral.native_runtime --strict
python -c "from experiment.finite_core_spectral.core import _backend; b,name=_backend(build_verbose=True); print('SPECTRAL_BACKEND:',name); assert name=='cpp'"
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd ATLAS_VERIFY
run_all.cmd FREEZE
run_all.cmd BASIC
run_all.cmd FULL
```

The recommended `PYTHONPATH` line is only a backwards compatibility fallback;
this version also repairs the extension's **package-relative import**. Use
an activated Python environment; do not silently run a different interpreter.
For an E010 comparison, supply `--dataset <verified consumer-export directory>
--records <exact record IDs>` to the **creator before FREEZE**, not afterwards.

The source kit itself supports a fast math-only test:

```cmd
python -m pip install -r requirements.txt
python -m pytest -q tests
```

## Outputs / state

Uses the framework's unique run ID and output archiving:
`./finite_core_spectral_abc_v0.2.0-outputs/`, with:
`abc_science/case_*.json`, `abc_science/zoom_N*.json`,
`abc_science/Q_ZOOM_SUMMARY.json`, `abc_science/RUBAN_BRIDGE.json`,
`abc_science/ABC_VERDICT.json`, complete `GATE_LEDGER.json`, 16-section
scientific LaTeX PDF report, SHA256 manifests and BLIND ZIP. Raw cases and
science reports are kept; the no-reveal guard remains enabled. Full runs can
be compute-heavy. Heartbeat shows liveness, NOT actual convergence.

## Explicit limitations

1. The ring C4 Fourier index m=2 is not transferable to a generic trefoil.
2. B0=0.154 is published input: fitting a minimum to it would be circular.
3. No q_ring = Lambda or q_ring = torus winding q=3 identification.
4. Two backends executing a *static* Biot-Savart subkernel (G10) does not
   independently replicate the full ring spectral Jacobian.
5. This v0.2.0 release does not reproduce Ruban's >300 travel-time result;
   no dynamic knot stability or Euler-medium self-confinement is certified.
6. Source availability of the user's framework, PyTorch Intel XPU, E010
   adapter and native Windows C++ toolchain must be checked locally.
7. The new zoom is evaluated only if original coarse candidate is unique;
   missing or ambiguous transitions => UNRESOLVED (never choose favored root).

Source literature: V. P. Ruban (2018), *Long-Lived Quantum Vortex Knots*,
JETP Letters **107**, 307--311, DOI 10.1134/S0021364018050120;
V. P. Ruban (2018), *Quasi-Stable Configurations of Torus Vortex Knots and Links*,
Journal of Experimental and Theoretical Physics **127**, 581--586,
DOI 10.1134/S106377611809008X.
