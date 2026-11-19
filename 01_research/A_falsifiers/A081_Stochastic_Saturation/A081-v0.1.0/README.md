# SST Stochastic Saturation Falsifier v0.1.0

**Status:** standalone evidence-first **MODEL PILOT**, not integrated into SST-Workbench or Framework 1.1.x, and **not a certified incompressible finite-core Euler solution**.

## Purpose

Falsify, within a precisely specified conservative filament **surrogate**, the proposed universality of the condenser-type saturation **function** in O'Hara et al. (2026):

\[
Q(t)=Q_{\mathrm{sat}}\left(1-e^{-(t-t_0)/\tau}\right).
\]

The paper's `Q` is **electric charge**. This falsifier's `Q` is **dimensionless relative length change**

\[
Q_{\rm SST}(t)=(L_1(t)-L_1(0))/L_1(0),\quad t_0=0.
\]

No inference connects measured triboelectric charge to vortex circulation.

## Design

- `ring`: isolated circular closed filament, benchmark; pure axial self-translation expected.
- `trefoil`: unforced free torus knot `T(2,3)`.
- `coupled`: trefoil plus a second **closed** circular filament, *fully mutually advected*, unlike a frozen background. No artificial imposed relaxation.
- Discrete regularized Biot-Savart evaluation, midpoint segments, fourth-order Runge-Kutta (RK4). Smoothing parameter stays **fixed**, so it is not a physical, dynamically deforming Euler vortex core.
- Quantities: relative length, regularized filament energy, filament impulse, sampled pair distance, prescribed circulations, chronology of local distance minima.
- Statistical comparison: held-out time interval plus corrected Akaike information criterion (AICc), with zero/linear/quadratic competing models.
- Synthetic positive/oscillatory controls verify the **statistical discrimination implementation only**, not the physical hypothesis.

## Reproduction

On Windows, install Python 3.11+:

```bat
python -m pip install -r requirements.txt
run_all.cmd
```

On Linux/macOS:

```sh
python -m pip install -r requirements.txt
./run_all.sh
```

Or run a faster low-resolution preflight:

```sh
python src/falsifier.py --n 48 --n-fine 72 --output SST_Stochastic_Saturation_v0.1.0-outputs/preflight_N48
```

Each run is deterministic (the synthetic controls use a fixed seed). The scripts create the full report and a source SHA-256 manifest. Output directory: `SST_Stochastic_Saturation_v0.1.0-outputs/`; companion archive: `SST_Stochastic_Saturation_v0.1.0_outputs.zip` and `.sha256` file. `run_all` overwrites the named pilot output but does not erase other output roots.

## Interpretation

The short pilot deliberately has **no demonstrated repeated collision cycle**. If few or no events occur, the repeated-interaction claim is **NOT_EVALUABLE**, not falsified. Numerical energy and spatial-convergence gates must pass before interpreting any negative model selection physically.

**Important:** Numerical regularization is not viscosity, but fixed-core regularized filament dynamics also does not automatically satisfy the full finite-core incompressible Euler equations. Length need not be conserved; circulation of the prescribed closed curves is constant by construction, so it cannot be used as the analogue of changing electric charge.

## Provenance and publication references

```latex
\bibitem{OHara2026}
T. F. O'Hara, A. C. Barnes, J. W. E. Drewitt,
N. Croll Dawes, and K. L. Aplin (2026),
"It takes two to tribo: Stochastic charge evolution in repeated binary
collisions of acoustically levitated particles,"
Physical Review E 114, 045409.
https://doi.org/10.1103/p9zp-hf26

\bibitem{Holm2006}
D. D. Holm, M. Nitsche, and V. Putkaradze (2006),
"Euler-alpha and vortex blob regularization of vortex filament and vortex sheet motion,"
Journal of Fluid Mechanics 555, 149--176.
https://doi.org/10.1017/S0022112006008846

\bibitem{Azzalini1985}
A. Azzalini (1985), "A class of distributions which includes the normal ones,"
Scandinavian Journal of Statistics 12, 171--178.

\bibitem{Kelvin1869}
W. Thomson (Lord Kelvin) (1869), "On vortex motion,"
Transactions of the Royal Society of Edinburgh 25, 217--260.
```
