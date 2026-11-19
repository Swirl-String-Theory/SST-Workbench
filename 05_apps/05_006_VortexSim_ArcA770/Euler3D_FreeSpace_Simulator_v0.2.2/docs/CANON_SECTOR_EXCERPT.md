# SST Canon v0.8.36 — implementation mapping (source trace)

Sources supplied in this conversation:
- `SST_CANON-v0.8.36.tex` around lines 7085–7124: conditional energy `E_SST = T_eff L + E_sub`, with `E_sub = E_bend + E_twist + E_Biot-Savart + E_core + ...` **as candidate subleading splitting**, not independent exact Euler Hamiltonian.
- `SST_CANON-v0.8.36-research-track.tex` around lines 4106–4230: research-track `E_eff = E_SI^(a) + T_eff L + B_eff integral kappa^2 ds + E_twist`, with `B_eff = c_B T_eff a_core^2` **ansatz**, and warning that `a_core` must respect geometric reach.
- `SST_CANON-v0.8.36.tex` around lines 6068–6088: energy screening functional is **not a derived SST Hamiltonian/mass theorem**.

## Decision for v0.2.0

Exact quadratic kinetic energy of the chosen smooth vortex-current field is reported as **one object**. It can be split into self-self and self-mutual bilinear terms without changing total energy. Renormalized self-energy is another accounting split with a specified logarithm and reference length, NOT added to the original energy.

`E_bend`, `E_twist`, `E_core` and `T_eff L` remain proposed **effective** terms and are not numerically added to the exact Biot–Savart value. No coefficient is inferred from particle masses or reported as measured. The geometry observable `B* = L integral kappa^2 ds` is computed, not called enstrophy.

For knot and background: `E_total=E_KK + E_BB + E_KB` with `E_KB=2 B(K,B)`. Within a predeclared renormalization scheme, `E_KK=E_log + E_finite` giving four accounting terms `E_BB + E_KB + E_log + E_finite`. No independent extra energy is thereby created.

**All forms involving localized mass, Compton, core-density or proton/electron labels remain outside the Euler self-energy calculations and are UNRESOLVED research-track claims.**
