# Ruban R0154 Ridgerunner Research v0.3.0

## Status
- Method change after v0.2.3 STRATEGY_CHANGE_NEEDED (tsnnls LA fatal).
- Freeze ACCEPTANCE_CRITERIA before new optimisation.
- Phase A first: fractional KKT + provenance; no solver-recovery claim until A passes.

## Native convention note
Ridgerunner rigidity columns use `0.5*(P-Q)/|P-Q|` (diameter form), not bare `n̂`.
Factor-of-two must be demonstrated, not hard-coded blindly.

## Stop rules
Inherited continuation stop rules + Phase B budgets; do not repeat failed Timewarp-on continue from v0.2.2 final indefinitely (T00 is bounded control only).
