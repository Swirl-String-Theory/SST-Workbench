# A084-v0.1.6 — Kelvin convergence before G3 long-orbit search

**Status: DEVELOPMENT / CPU software validated / N=256 campaign NOT EXECUTED IN THIS PACKAGE.**

The version builds on A084-v0.1.5, retaining its native Intel Arc A080 SYCL DD32 worker unchanged. It implements a fixed-final-time Kelvin-circulation convergence experiment for material tracer rings in **one and the same nonlinear incompressible Euler velocity field**. This experiment does not claim a continuum material vortex tube, an Euler periodic orbit, an eigenfrequency, or a Swirl Clock.

## Scientific question

For a material loop \(C(t)\) advected by a smooth, unforced incompressible Euler field, Kelvin's circulation theorem predicts

\[
\Gamma_C(t)=\oint_{C(t)} \mathbf u\cdot d\boldsymbol\ell=\Gamma_C(0).
\]

The code approximates the integral using material tracer polygons and a chord-midpoint quadrature. It is important to separate:

* **Ring quadrature error:** compare 8, 16, 32 material markers per ring, transported **simultaneously by exactly the same Euler trajectory**, not three unrelated velocity evolutions.
* **Time integration error:** run the entire paired RK4 (fourth-order Runge–Kutta) Euler/tracer integrator at \(\Delta t\), \(\Delta t/2\), \(\Delta t/4\), with exactly **the same final time** and validated identical starting-field SHA-256.
* **Spatial error:** independent \(N\)-refinement, kernel-profile and box-domain sweeps are NOT part of v0.1.6 and remain outstanding. A single N=256 run does not certify continuum Kelvin conservation.

At every time level the loop circulation is measured using:

\[
\Gamma_{j,M}(t)\approx \sum_{k=0}^{M-1}
\mathbf{u}\left(\frac{\mathbf X_{j,k}+\mathbf X_{j,k+1}}2,t\right)
\cdot(\mathbf X_{j,k+1}-\mathbf X_{j,k}),\quad M=8,16,32.
\]

The rings are initialized with the same physical marker radius, at the same 64 Ruban centerline labels, with nested angular grids. Different M means different numerical approximation to the *same* material ring.

**Caution:** straight chords between advected vertices are not themselves exact material curves. This is why increasing M and the interpolation test are indispensable.

## Canonical experiment

| Variable | Value | Scope |
|---|---:|---|
| N | 256 | 3D periodic Euler grid |
| L | 5.0 | Solver length unit |
| R0 | 1.0 | Ruban torus scale |
| B0 | 0.154 | Ruban geometrical offset |
| Gamma | 2 pi | Solver circulation unit |
| Core mollifier width a | 0.12 | Gaussian finite-core, NOT Ruban delta |
| Material ring radius | 0.06 | Not proven physical core boundary |
| Centerline stations | 64 | Fixed material labels |
| Markers per ring | 8, 16, 32 | Shared Euler field per run |
| Background multiplier | +1 | Fully coupled periodic shear, no frozen external force |
| dt | 0.00025 | Baseline RK4 step |
| Steps | 2, 4, 8 | Across dt, dt/2, dt/4 |
| Fixed final time | 0.0005 | Same for all runs |
| a/dx | 6.144 | Passes 4-cell minimal screen, NOT spatial convergence |

**No estimated RAM limit prevents an actual N=256 attempt.** Real OS/NumPy errors determine whether each stage can execute. The three CPU stages run sequentially and save only scalar JSONL diagnostics, 64 ring values per resolution in final JSON, and minimal run metadata. No 3D velocity snapshot history is stored. Peak process memory is NOT measured unless sampled process RSS is available; RSS samples are not a true peak estimate.

## Windows commands

Install **beside** v0.1.5 in `A084_Trefoil_clock-Mode`, not over it.

```bat
cd /d "C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A084_Trefoil_clock-Mode\A084-v0.1.6"
python -m pip install -r requirements.txt
run_all.cmd
run_kelvin_n16_smoke.cmd
```

Recommended first hardware run: begin with the coarse N=256 stage, inspect its numeric diagnostics, then resume without redoing the completed stage:

```bat
run_kelvin_n256_first.cmd
```

This prints a new folder in `..\A084-v0.1.6-outputs\kelvin_n256_<timestamp>`. Reuse that exact folder:

```bat
run_kelvin_n256_resume.cmd "..\A084-v0.1.6-outputs\kelvin_n256_<timestamp>"
```

Alternatively, to perform the entire N=256 campaign in one command:

```bat
run_kelvin_n256.cmd
```

On interruption, completed stages are preserved. The `--resume` path validates result hashes and configuration hashes before skipping successful stages. It will **never overwrite partial or completed evidence**. If a stage was interrupted partway through, archive the partial campaign and start a new one for that stage; this release does not claim a full-field checkpoint/restart mechanism.

### Outputs

```text
A084-v0.1.6-outputs/kelvin_n256_<timestamp>/
  CAMPAIGN_CONFIG.json
  CAMPAIGN_STATE.json
  dt/
    RUN_STATE.json
    config.json
    kelvin_stream.jsonl
    KELVIN_STAGE.json
    KELVIN_STAGE.sha256
  dt_half/...
  dt_quarter/...
  KELVIN_CONVERGENCE.json
  KELVIN_CONVERGENCE.sha256
  FALSIFIER_REPORT.pdf  # local development renderer; NOT app_07
```

Each stage includes the full initial field SHA-256 for equality checking, energy and divergence diagnostics, observed maximum Courant–Friedrichs–Lewy (CFL) number, maximal Kelvin drift for every M, and per-ring initial/final circulations.

## Interpreting gates

| Gate | Requirement | v0.1.6 status |
|---|---|---|
| K0 | Same initial Euler field/config; equal final times | Checked by campaign evaluator |
| K1 | Material ring hierarchy: nested 8,16,32 | Implemented; analytic/regression tests |
| K2 | Ring-quadruple convergence at initial/final T | Diagnostic; no universal tolerance claimed |
| K3 | dt/2, dt/4 refinement at fixed T | Diagnostic; no asymptotic-order certification claimed |
| K4 | Continuum Kelvin conservation | BLOCKED pending independent N/profile/interpolation ladder |
| G3 | Relative equilibrium/periodic material Ruban tube | UNRESOLVED; never auto-passed |
| G4 | Qualified intrinsic eigenmode | BLOCKED_G3 |
| G7 | Intel Arc/CPU full material-tracer parity | NOT EXECUTED for new tracker |

The synthetic shear regression \(u_x=A\sin(2\pi y/L)\) is an exact stationary Euler background. It tests quadrature against analytically advected particles, not an SST prediction.

## Provenance constraints

- Source is a new version, and v0.1.5 is unmodified.
- The original `vendor/a080_native_sycl/` source and binary have identical hashes to v0.1.5. The new Kelvin tracker runs on **CPU NumPy FP64**; do not call existing Intel Arc paired Euler output a G3 or Kelvin tracker run.
- The source references Euler Trajectory Generator v0.4.0 and Canonical Framework v1.1.2 but does not establish independent upstream source verification or a Framework FREEZE/CERTIFY run.
- PDF Visualizer / app_07-v0.2.0 has not been run in this release.
- `N=16` output is solely software validation; underresolved physical core and no long G3 time evolution.

## References (copy-ready LaTeX)

```latex
\begin{thebibliography}{9}
\bibitem{Kelvin1869}
W. Thomson (Lord Kelvin) (1869),
On Vortex Motion, Transactions of the Royal Society of Edinburgh
25, 217--260. https://doi.org/10.1017/S0080456800028179

\bibitem{Saffman1992}
P. G. Saffman (1992),
Vortex Dynamics, Cambridge University Press.
https://doi.org/10.1017/CBO9780511624062

\bibitem{Cantwell2013}
B. J. Cantwell (2013),
Elements of Potential Flow, Stanford University AA200 Course Notes,
Chapter 10, Section 10.9, Virtual Mass.
\end{thebibliography}
```
