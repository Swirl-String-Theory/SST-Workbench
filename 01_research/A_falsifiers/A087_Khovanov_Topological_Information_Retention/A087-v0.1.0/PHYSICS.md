# Scientific protocol

## Research hypotheses and limits

H1a (public algebraic control): for the Borromean link and three-component unlink, all pairwise linking numbers vanish, but their unreduced even Khovanov homology over F2 differs. H0a: these two diagrams have the same graded homology. Exact integer comparison; no fitted tolerance. The unlink and Borromean comparison establishes degeneracy of linking and, **assuming zero self-linking in the thin-tube approximation**, of helicity; it is not a measurement of a finite-core Euler field or a comparison at equal Jones polynomial.

H1b (numerical screening): resolved sampled ordered passive tracers from the pinned isolated Ruban seed have constant graded Kh at all saved time samples. H0b: at least one reproducible difference remains under independent refinement. A difference at one projection/resolution is not a physical falsification. Smooth inviscid Euler transports material curves by a diffeomorphism while regularity holds; a true topology change would first require checking discretization, reconstruction, singularity, and assumptions. Equal Kh is necessary but not sufficient for isotopy.

H1c (future, not evaluated): preregistered topology features improve held-out prediction beyond classical invariants and geometry; H0c: no improvement. No fitting or blind dataset in v0.1.0. G7 stays BLOCKED until independent cohort and frozen endpoint/statistical test exist.

## Equations

- Cube state `s` has h=|s|-n_-, q=|s|+n_+-2n_-+k-2a, k circles, a labels x. Frobenius algebra F2[x]/(x^2), deg(1)=+1, deg(x)=-1. Multiplication m(1,1)=1, m(1,x)=m(x,1)=x, m(x,x)=0; Delta(1)=1⊗x+x⊗1, Delta(x)=x⊗x. Signs vanish over F2. Every differential is checked for d²=0.
- Kh dimensions: dim H^{i,j}=dim C^{i,j}-rank d^{i,j}-rank d^{i-1,j}. All integer/dimensionless. Unreduced graded Euler characteristic J(q)=sum (-1)^i q^j dim Kh^{i,j}. The mirror map reverses both gradings over F2. This does not resolve integral torsion.
- Pairwise linking Lk_ij=1/2 sum of oriented mixed crossing signs (dimensionless). Thin-tube helicity H=sum Gamma_i² SL_i +2 sum_{i<j} Gamma_i Gamma_j Lk_ij (m^4/s^2). For zero self-linking and all pairwise Lk=0, H=0 for arbitrary circulation; no physical helicity measurement implied.
- Euler equations: ∂_t v+(v·∇)v=-∇p/rho_f; ∇·v=0. Both momentum terms m/s². Material line evolves dX/dt=v(X,t), m/s. ETG uses solver units; no imposed SST physical calibration.
- Ordinary Kh is invariant under ambient isotopy, including Reidemeister I; it deliberately does not retain ribbon framing. G4 must use independent material ribbon data (Tw+Wr, self-linking) to test framing; chirality is distinct from orientation reversal.

## Numerics and stop rules

Projection uses three fixed nonparallel directions (1,2,3),(2,-3,5),(5,4,-2); center and normalize each frame by maximum point distance, tolerance 1e-8. Reject degenerate projected edges, ambiguous vertex/depth/collinear/triple crossings; at least two valid projections must agree in *full graded* Kh and pairwise linking. Max 10 crossings, 250000 chain generators, 32–256 ordered distinct markers and 257 frames per pilot. No skipped frame, no adaptive selection of favorable projection. A rejected projection is retained with reason. A disagreement or budget excess remains unresolved. Source files, seed SHA, marker ordering, output files, initial and final time are checked before scoring. A075 only, no guessed segmentation of A077.

Numerical retention remains screening even if every sampled frame agrees. Future independent refinement must include N=48,64,80,96 at fixed T/dt; dt,dt/2,dt/4 at fixed T/grid; marker refinement within original seed cardinality; core/box studies separate from pure grid convergence; material tube/vorticity transport and continuous segment-clearance audit. This version does not prove continuity between samples, periodic orbit closure, or a skein lasagna module. No electronic observables computed.

## Dependencies and authority

G0→G1→G2, G0→G3/G4, G2→G5→G6, G2/G3/G4→G7, G2→G8. Native framework ledger preserves diagnostic vs prerequisite qualification. The framework's official freeze/certify pipeline has its own gate semantics and is not executed. No public controls are called blind. Source/protocol changes require a new version before an actual blinded study.
