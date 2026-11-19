# A075-v0.2.13 Scientific protocol

The v0.2.12 solver gave a small finite-N shape residual but stopped its last two refinements with a line-search failure. This release does not edit those results.

## Operators

For \(R_0=1, \Gamma=2\pi\), the nonlocal velocity is

\[
\mathcal V_\mathrm{nl}(X)(\theta)=\frac12\int_0^{2\pi}\frac{X'(\phi)\times (X(\theta)-X(\phi))}{(|X(\theta)-X(\phi)|^2+\delta^2)^{3/2}}\,d\phi.
\]

The **same** local term \(c_\delta\,X'\times X''/|X'|^3\) is added in each quadrature, where \(c_\delta=(\Lambda-\ln(1/\delta))/2\). \(\Lambda\) is fixed only for the parameter sensitivity scan.

## Gauge-fixed shape dynamics

Let \(X=X_0+u n_1^0+v n_2^0\), with fixed reference normal frame \(E=(n_1^0,n_2^0)\), current tangent \(t\), \(P=I-tt^T\). The local metric is \(M=E^TPE\), so the gauge-chart coordinate velocity of any spatial velocity \(W\) is \(g_W=M^{-1}E^TPW\). Axial symmetry velocity columns are \(C=(g_{e_z},g_{e_z\times X})\), gauge-phase basis \(Q\) is inherited from the reference. Then

\[
\dot z=g_{\mathcal V}-C(Q^TC)^{-1}Q^Tg_{\mathcal V},\quad Q^T\dot z=0.
\]

This enforces the phase constraints at all perturbed shapes, including the linearized dependence of \(U,\Omega\) on the shape. For qualification-only finite N, let \(Z\) span the null space of \(Q^T\) and define \(J_\mathrm{red}=Z^TD\dot z\,Z\). Full dense diagonalization only for \(N\le96\); a larger calculation is explicitly partial. No numerical spectrum is evaluated on an unqualified root.

## Fixed physical/model parameter gates

G0: independent source SHA-256. G1: trap-vs-Gauss6 and Gauss4-vs-Gauss6 projected RMS differences below 1e-7. G2: at least three successive 2x spatial refinement levels with max segment/delta <=.25, fixed delta=.05. G3: max of the three residuals below 1e-8. G4: rigid axial speed changes <=5e-5 between the three levels. G5: previous Newton root must stop by verified `FINITE_N_CANDIDATE`, not LINESEARCH_STALLED. G6: independent equilibrium solver success at each of three converged N levels; NOT satisfied by interpolation of one fixed parent shape. All seven gates needed for *numerical qualification*; no finite number of passes supplies a mathematical existence theorem.

The fixed shape sensitivity to changing regulator delta is *not* evidence of core limit existence. The arbitrary .25 resolution ratio and 1e-8 target are explicit engineering qualification thresholds, not physical critical constants.
