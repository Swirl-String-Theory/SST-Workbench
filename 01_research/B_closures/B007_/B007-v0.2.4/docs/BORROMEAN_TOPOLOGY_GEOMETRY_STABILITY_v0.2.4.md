# B007 v0.2.4 — Borromean Topology, Geometry & Dynamic Stability Qualification

## Executive scientific status

**DEVELOPMENT_REDUCED_FILAMENT; MILNOR_MU123_UNRESOLVED; FULL_EULER_NOT_RUN.**

This is a self-contained extension of the already existing B007 v0.2.3 ATLAS consumer, not a replacement. All original 0.2.3 source files, tests, E010 code and original four custom Borromean candidate datasets remain included. The new `BORRO` subcommand is independent of `ATLAS` and the legacy `--family` interface. There is no extension of the canonical B007 family index or unverified registration mutation.

## Scientific falsification hypothesis

Claim to test: BALANCED could form a more coherent, dynamically persistent link than FLAT in unforced, incompressible inviscid flow. Define equal circulation convention per component or equal *total* circulation; do not mix them. A smaller instantaneous free six-parameter rigid residual is not an indicator of stable motion by itself. Adversarial counterexamples: coincidentally good instantaneous fit with rapid subsequent deformation, apparent long persistence due to regularization, loss of topology on material cores, invalid source interpolation, spatial/temporal underresolution, or nontrivial finite-time transient growth.

## G0: source provenance

- SHA-256 checks of original source files performed via `verify_source` before any calculation.
- The four families: `BORRO_BALANCED`, `BORRO_FLAT`, `BORRO_5_5_6_TIGHT`, `BORRO_6_6_5_SOFT`.
- Per-component **original** vertex counts for BALANCED/FLAT: 38/34/33 (no independent high-resolution files).
- For mixed knot links, original N2048 files and N1024 reference files are distinct inputs; run `--source reference` only for those.
- Preserve SHA-256 in `RUN_CONFIG.json` and in the G1 topology report, plus `MANIFEST_SHA256.json` per finished run.

## G1a: topological verification route

For each original *oriented polygonal component* choose four independent regular projection directions. Compute the signed crossing count at nonadjacent projected segments. Under a regular projection, each two-component linking number is one half the sum of crossing signs. Detect ambiguous vertex crossings or coincident depth and refuse such a projection. Require integer consistency of all valid projections.

For individual unknotted components, a valid projection without any *self crossings* is a sufficient positive condition on a previously embedded polygon. It does not identify the entire link.

Even if all three individual components are unknots and pairwise linking is zero, **this does not imply Borromean topology**: the three-component unlink has the same diagnostics. Require a verified Milnor triple invariant `|bar_mu_123|=1` and verify that each pair forms an unlink, with independent link group / Seifert surface certification. Not calculated in B007 v0.2.4; `G1_MILNOR_CERTIFICATION_REQUEST.json` provides a source-hash-bound proof request for an independent topology package/implementation. A claimed 5_2 or 6_1 component is *not* an unknot, so those mixed links must be considered generalized links, not strict classical Borromean rings unless independent topology proves otherwise.

Numerical polygon crossing arithmetic is double precision. Thus even consistent integer crossing counts are **numerical topology diagnostics, not certified exact arithmetic / validated proof**.

## G1b: *new model geometry*, not invented source information

New optimized source-control polygon: minimize

\[
J(\mathbf P)=\sum_i\|\mathbf P_i-\mathbf P_i^{(0)}\|^2 +
 \alpha\sum_i\|\mathbf P_{i-1}-2\mathbf P_i+\mathbf P_{i+1}\|^2.
\]

A nonzero \(\alpha\) really changes the geometry of the source control points. This is not just resampling. If the source polygon has minimum separation \(d\) between nonadjacent edges and maximum vertex motion \(\delta\), then \(2\delta<d\) is a conservative componentwise separation requirement along the linear homotopy. Additionally verify the adjacent edge cross product remains nonzero using a conservative perturbation bound. On nondegenerate polygons these establish *numerical support for a sufficient PL ambient-isotopy condition*. Do not describe floating-point checks as exact formal proof.

The derived smooth C2 cubic curve is an additional model candidate, **not an independently acquired high-resolution source and not automatically topologically certified**. It is exported for later controlled geometric or finite-core studies but not silently substituted into G2. For mixed links >400 source segments, a global source-edge clearance is **not** computed: refined control candidates are blocked, raw input remains available.

## G2: paired material filament dynamics

For each candidate, at a fixed regularization \(\sigma/R_0=e^{-\Lambda}\), integrate all three coupled filaments using regularized midpoint Biot–Savart and second-order Heun, with the chosen component circulations. Apply one globally volume-preserving small shear to initialize an independent perturbed trajectory. Do not remesh during the integration. Record at identical material correspondences:

- matched-rigid shape drift, with orthogonal Procrustes/Kabsch alignment;
- pairwise perturbation amplification \(A(t)=d(t)/d(0)\);
- sampled maximum amplification, final length drift, instantaneous six-parameter rigid velocity residual;
- finite-time log amplification \(\ln A(T)/T\).

**These are reduced filament-model diagnostics, NOT a full finite-core vortex tube, nor 3D incompressible Euler certification.** The shear is volume-preserving in ambient coordinates but the model filament has not been embedded in a verified, divergence-free material core.

## G3: independently frozen convergence (minimum three levels each)

Use `--spatial-points 256,512,1024` and `--time-steps 64,128,256` or comparable strictly increasing values, **always the same physical final time T**. Spatial diagnostics compare at the largest step count; temporal diagnostics compare at the largest vertex count. Main metrics: finite-time amplification, peak observed amplification, shape drift, length drift, final free rigid residual.

Conservative screening limits: maximum segment length divided by regularization width <=0.5, and \(\Delta t/\sigma^2\le0.2\), in the project's dimensionless convention; these numbers are user-configurable research heuristics and **not universal CFL or mathematical convergence theorems**. Require the last error level to decrease and be less than `--relative-tolerance` in both sectors. Passing yields only `SCREENING_CONSISTENT_NOT_CERTIFIED`, never physical stability certification.

Detailed raw time-series are stored for every actual run, not only aggregate scores. Falsifier roots are immutable: an existing `--run-id` is refused. An interrupted run is marked `INCOMPLETE_DO_NOT_PROMOTE.txt` and is not packaged as complete.

## G4: physical fluid admissibility

Not run. Requires an independently qualified divergence-free finite-core Euler initial field, source regularity controls, body/periodic boundary conditions, full-field vorticity residual and pressure projection, spectral and nonlinear growth, material topology checks, spatial-temporal convergence and componentwise backreaction. A low filament rigid-motion residual alone cannot discharge G4.

## Reproducible ordered Windows commands

```bat
py -m pip install -r requirements.txt
run_all.cmd BORRO --family BORRO_BALANCED,BORRO_FLAT --spatial-points 128,192,256 --time-steps 32,64,128 --final-time 0.03 --lambda-values 3.4 --geometry both --run-id BORRO_BF_MEDIUM
run_all.cmd BORRO --family BORRO_BALANCED,BORRO_FLAT --spatial-points 256,512,1024 --time-steps 128,256,512 --final-time 0.03 --lambda-values 3.4 --geometry both --run-id BORRO_BF_HIGH
run_all.cmd BORRO --family BORRO_5_5_6_TIGHT,BORRO_6_6_5_SOFT --source original --geometry raw --spatial-points 128,256,512 --time-steps 64,128,256 --final-time 0.03 --lambda-values 3.4 --run-id BORRO_MIXED_RAW
```

These are example commands and must be run locally for long high-resolution evidence; the distributed low-resolution pilot only establishes executable pipeline behavior.

## References

```latex
\bibitem{Milnor1954} J. Milnor (1954),
``Link Groups,'' Annals of Mathematics 59, 177--195.
https://doi.org/10.2307/1969685

\bibitem{MellorMelvin2003} B. Mellor and P. Melvin (2003),
``A Geometric Interpretation of Milnor's Triple Invariants,''
Algebraic & Geometric Topology 3, 557--568.
https://doi.org/10.2140/agt.2003.3.557

\bibitem{DeTurckEtAl2013} D. DeTurck, H. Gluck, R. Komendarczyk,
P. Melvin, C. Shonkwiler, and D. S. Vela-Vick (2013),
``Generalized Gauss maps and integrals for three-component links:
Toward higher helicities for magnetic fields and fluid flows,''
Journal of Mathematical Physics 54, 013515.
https://doi.org/10.1063/1.4774172

\bibitem{EncisoPeraltaSalas2015} A. Enciso and D. Peralta-Salas (2015),
``Existence of knotted vortex tubes in steady Euler flows,''
Acta Mathematica 214, 61--134.
https://doi.org/10.1007/s11511-015-0123-z
```
