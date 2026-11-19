# A080-v0.3.13 — Actual post-projection vorticity field-line winding

**Scientific status:** `UNRESOLVED`. This is a new, unblinded, exploratory
measurement gate (WG13) following the v0.3.11/v0.3.12 twist-sweep and mirror
experiments. It must not be retroactively called preregistered confirmation.

## Precisely what is measured

The initial Euler velocity field is built **exactly** as in v0.3.12:
`base_components` → Gaussian raw vorticity → divergence-free Fourier
projection → spectral Biot–Savart inversion, with two-thirds wavenumber
truncation. The tracer then obtains the *actual resolved vorticity* by
spectrally curling the projected velocity, i.e.

\[
\boldsymbol\omega_{n,\perp}=\nabla\times\mathcal P\mathbf u_n,
\quad
\frac{d\mathbf X_f}{d\ell}=\frac{\boldsymbol\omega_{n,\perp}(\mathbf X_f)}
{|\boldsymbol\omega_{n,\perp}(\mathbf X_f)|}.
\]

This field is evaluated using periodic cubic interpolation with its spline
coefficients precomputed **once**, followed by an independent RK4 fieldline
tracer. Start points span multiple normal-plane phases and normalized core
radii. The centerline is used as the explicit *reference tube*, **not** as the
vorticity streamline itself. At full centerline advances, the tracer measures
unwrapped normal-plane angle using a **globally periodic, torus-radial normal
frame**. Its definition is recorded in source and output. For K traversals:

\[
\nu_n^{(K)}=\frac{\Delta\vartheta_f}{2\pi K},\qquad
\delta\nu_n=\nu_n-\nu_0.
\]

The absolute frame rotation is gauge/convention-dependent; the signed
change relative to the same geometry's n=0 control is the relevant
input-pitch check. **Neither `n` nor `ν` is silently rounded to an integer.**
The input-pitch agreement hypothesis `δν≈n` is independently falsifiable
and is not imposed during measurement. Section-return displacement is also
recorded; **a finite-pass rotation number is not a fieldline knot invariant.**

## Fail-closed rules

- A line that exits the admitted core, loses a stable axial direction,
  approaches the axis too closely to define angle, falls below the projected
  vorticity floor, aliases angular unwrap, or fails to complete all requested
  turns returns `UNRESOLVED_...`, not a fictitious zero rotation.
- Every seed reports traced steps, crossings, radial bounds, minimal
  axial alignment and omega, maximum step-angle, and return displacement.
- A case with any failed seed remains `UNRESOLVED_INCOMPLETE_TRACERS`, even
  if provisional medians from other seeds exist.
- The public runner is a **CPU NumPy/SciPy** diagnostic on the actual projected
  initial field. It is **not a GPU execution**, **not an additional independent
  Euler solver backend**, and **not a formal Framework G8 PASS**.
- Study `N=64→128`, fieldline RK4 step-length halving, interpolation
  order 1→3, two or more passes, and multiple radial seeds with *exactly*
  matched box/core/centerline sampling and orientation. Compare with
  `compare_vorticity_winding_runs.cmd`.
- Preserved winding at `t>0` requires vorticity snapshots from the evolving
  full Euler field; WG13 currently measures `t=0` only.
- The canonical Ruban geometry and symmetry convention of v0.3.12 are
  unchanged; original `n` pairs with mirror `-n` under z-reflection.

## Install / run

Place the extracted `A080-v0.3.13` beside the existing versions:

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\A080-v0.3.13
python verify_selfcontained.py
python -m pytest -q tests_a080
run_all.cmd FREEZE
```

Independent gate, initial `N=64` sweep (host CPU diagnostic):

```bat
run_vorticity_winding_gate.cmd --N 64 --n-values 0,-3,-2,-1,+1,+2,+3 --box 3.2 --core 0.12 --samples 512 --seed-angles 4 --seed-radii 0.45,0.65 --passes 2 --step-fraction 0.25 --interp-order 3
```

Next spatial level, the *same* setup at `N=128`:

```bat
run_vorticity_winding_gate.cmd --N 128 --n-values 0,-3,-2,-1,+1,+2,+3 --box 3.2 --core 0.12 --samples 512 --seed-angles 4 --seed-radii 0.45,0.65 --passes 2 --step-fraction 0.25 --interp-order 3 --allow-expensive
```

Read-only comparison; both result ZIPs, hashes and every internal manifest
entry are verified, and unmatched test parameters are rejected:

```bat
compare_vorticity_winding_runs.cmd --run-a "<N64-output.zip>" --run-b "<N128-output.zip>" --mode spatial --tolerance 0.1 --output "<new_comparison.json>"
```

Opt-in to the native Intel Euler research run (still not Framework-native
worker-attested):

```bat
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat"
build_native_dd32.cmd
run_gpu_dd32_native.cmd --N 64 --n-values 0,+1,+2 --t-end 0.035 --dt-max 0.00175 --box 3.2 --core 0.12 --epsilon 0.00001 --samples 512 --with-winding-gate
```

A separately executed host CPU pilot at N=64 measured all seven pitches with
56/56 finite-pass tracers. The controlled N=64 vs N=128 subset (n=0,+/-1)
differed by at most 0.01136 turns in measured extra winding. No t>0
fieldline winding has been measured yet.

The independent gate writes a **create-only**
`A080_v0.3.13_PROJECTED_WINDING_...-outputs_DIAGNOSTIC.zip`,
its `.sha256` sidecar, and a run-specific standalone
`..._DIAGNOSTIC_FALSIFIER_REPORT.pdf`, with `REPORT.pdf` **inside the ZIP**.
The native Intel optional switch puts `VORTICITY_WINDING_GATE.json` and the
same gate's summary into the GPU diagnostic archive/REPORT.pdf.

**Note:** This is not yet a closed-fiber or long-time topological knot
classification, nor a proof that imposed vorticity pitch is integer winding.

## References

```latex
\bibitem{Moffatt1969} H.~K. Moffatt (1969),
``The degree of knottedness of tangled vortex lines,''
\emph{Journal of Fluid Mechanics} \textbf{35}, 117--129.
DOI: \url{https://doi.org/10.1017/S0022112069000991}.

\bibitem{CooleyTukey1965} J.~W. Cooley and J.~W. Tukey (1965),
``An algorithm for the machine calculation of complex Fourier series,''
\emph{Mathematics of Computation} \textbf{19}, 297--301.
DOI: \url{https://doi.org/10.1090/S0025-5718-1965-0178586-1}.
```
