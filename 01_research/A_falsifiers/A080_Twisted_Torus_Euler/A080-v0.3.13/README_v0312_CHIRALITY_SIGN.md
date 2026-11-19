# A080-v0.3.12 — Chirality-sign gate (experimental)

New version **beside**, never replacing, v0.3.11; no mutation of the embedded
Framework v1.1.2 or native C++/SYCL/DD32 Euler computational kernel.

## Objective and sign convention

The old, unchanged centerline has toroidal/poloidal winding **(+2,-3)**,
not the conventional all-positive pair. A true physical z-reflection with
reverse traversal yields **(-2,-3)** and preserves positive circulation along
the local oriented tangent. It is labeled `--chirality mirror`; the old original
geometry is the **default**, labeled `--chirality original`.

For the polar velocity reflection M = diag(1,1,-1):

- u0_m(Mx) = M u0_o(x)
- u1_m(Mx) = - M u1_o(x)
- perturbation_m(Mx) = M perturbation_o(x)
- Therefore **original n ↔ mirror -n**; sigma and delta-sigma should stay
  equal, **not change sign**, under matched mirrored perturbations.

The reflected perturbation is essential. Holding the laboratory-frame kick
unchanged does **not** define the symmetry test. The numerical input pitch
integer is not a certified winding number of projected vorticity field lines.

## Commands (Intel Arc A770, oneAPI environment)

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\A080-v0.3.12
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat"
python verify_selfcontained.py
python -m pytest -q tests_a080
run_chirality_sign_gate.cmd --N 16 --with-dynamics
build_native_dd32.cmd
run_gpu_dd32_native.cmd --preflight-only
```

The gate executes deterministic CPU reference checks on a small grid; a gate
PASS is **sign consistency only**, not physics certification. The GPU workers
run a further host gate before science and include `CHIRALITY_SIGN_GATE.json`
in the immutable diagnostic output ZIP with `REPORT.pdf`.

## Controlled reflected-pair run

Old/original baseline (unchanged seed):

```bat
run_gpu_dd32_native.cmd --N 128 --n-values 0,+2 --t-end 0.14 --dt-max 0.000875 --box 3.2 --core 0.12 --epsilon 0.00001 --samples 1024 --chirality original
```

Geometrically reflected pair with mirrored perturbation and reversed sign:

```bat
run_gpu_dd32_native.cmd --N 128 --n-values 0,-2 --t-end 0.14 --dt-max 0.000875 --box 3.2 --core 0.12 --epsilon 0.00001 --samples 1024 --chirality mirror
```

**Compare the `n=+2` original with `n=-2` mirror**, not the same numerical n.
Expect matched growth rates and energy, opposite helicity and a reversed
poloidal/toroidal chirality product (not verified on Arc until actually run).
Run at `N=16` first if a compiler/runtime change affects numerical parity.

## Gate meanings

- **CS01** Geometric winding and exact curve mirror: deterministic PASS/FAIL.
- **CS02** Projected base/pitch velocity reflection parity: deterministic PASS/FAIL.
- **CS03** Same physically reflected divergence-free perturbation: PASS/FAIL.
- **CS04** Optional short Euler trajectory mirror parity: PASS/FAIL or NOT_EXECUTED.
- **G8 winding** Trace vorticity lines after Fourier projection and certify topology:
  **UNRESOLVED_NOT_MEASURED**. Do not confuse it with CS01.

This does not retroactively alter the v0.3.11 historical results. Backend
execution status and full physics certification remain independent.

## Compare archived full sweeps

After a new matched mirrored run has finished, compare its ZIP to the already
uploaded v0.3.11 original full sweep. The comparison checks sidecar SHA-256
when present, ZIP contents against their manifest, identical numerical inputs
and exact physical observation times, paired twist labels, signed helicity
parity, growth slopes and raw separation histories:

```bat
compare_chirality_runs.cmd --original "<original_v0311_DIAGNOSTIC.zip>" --mirror "<mirror_v0312_DIAGNOSTIC.zip>" --output "<new_result.json>"
```

Unmatched case sets, different physical inputs or backend types, stale/modified
archives, or parity violations fail closed. The comparison output is
`PASS_MIRROR_PARITY_DIAGNOSTIC_ONLY` or `FAIL_MIRROR_PARITY`, never a physical
falsification certificate.

**Epistemic status:** This gate is a new exploratory v0.3.12 amendment made
*after seeing the original v0.3.11 twist sweep*, not a blind, preregistered
confirmation. Mirroring the same seed never supplies an independent geometry
family. A mirror PASS should reproduce the historical twist responses, not
turn their sign negative.
