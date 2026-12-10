"""Full gate registry for v0.3.4. scientific_status ≠ execution_state."""

from __future__ import annotations

from .constants import (
    EXEC_EXECUTED,
    EXEC_NOT_EXECUTED,
    GATE_BLOCKED,
    GATE_FAIL,
    GATE_PASS,
    GATE_UNRESOLVED,
    SCHEMA,
    VERSION,
)
from .paths import OUT
from .records import jdump, jload, make_gate


def main() -> int:
    eq = jload(OUT / "experiments" / "eqmult_finish.json", default={}) or {}
    geom = jload(OUT / "experiments" / "geometry_matrix.json", default={}) or {}
    hydro = jload(OUT / "hydrodynamics" / "summary.json", default={}) or {}
    clean = jload(OUT / "gates" / "cleanroom.json", default={}) or {}

    gates = []
    gates.extend(eq.get("gates") or [])
    gates.extend(geom.get("gates") or [])
    gates.extend(hydro.get("gates") or [])

    # Candidate-specific / protocol gates (not collapsed 1–11).
    gates.append(
        make_gate(
            gate_id="G_CONTACT_COMPLETENESS",
            description="Contact-set completeness evaluated on dual parents",
            scientific_status=GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED,
            reason="Independent contact completeness remains UNRESOLVED without exhaustive strut certification",
            candidate_id="P00",
        )
    )
    gates.append(
        make_gate(
            gate_id="G_KKT_FULL_CONDITIONS",
            description="Full KKT conditions on original-objective residual",
            scientific_status=GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED if geom.get("rows") else EXEC_NOT_EXECUTED,
            reason="Per-candidate χ recorded; joint local certification not claimed PASS",
        )
    )
    gates.append(
        make_gate(
            gate_id="G_EQMULT_DECAY_CONTINUATION",
            description="Decay schedule 0.25→…→0 executed on patched exe",
            scientific_status=GATE_PASS
            if any(r.get("id") == "G05" and r.get("execution_state") == EXEC_EXECUTED for r in (geom.get("rows") or []))
            else GATE_FAIL,
            execution_state=EXEC_EXECUTED
            if any(r.get("id") == "G05" for r in (geom.get("rows") or []))
            else EXEC_NOT_EXECUTED,
            candidate_id="G05",
        )
    )
    gates.append(
        make_gate(
            gate_id="G_REDISTRIBUTION_SAFETY",
            description="Redistribution accepts only under TOL_PRIMAL_FEAS_REL",
            scientific_status=(
                GATE_PASS
                if any(
                    r.get("id") == "G06" and (r.get("redistribution") or {}).get("accepted")
                    for r in (geom.get("rows") or [])
                )
                else GATE_FAIL
            ),
            execution_state=EXEC_EXECUTED
            if any(r.get("id") == "G06" for r in (geom.get("rows") or []))
            else EXEC_NOT_EXECUTED,
            candidate_id="G06",
            reason="FAIL means rejected under frozen tolerance (rollback); not a soft waiver",
        )
    )
    gates.append(
        make_gate(
            gate_id="G_CLEANROOM",
            description="COMPLETE archive unpacks and runs unittest without Workbench sys.path",
            scientific_status=clean.get("scientific_status", GATE_BLOCKED),
            execution_state=clean.get("execution_state", EXEC_NOT_EXECUTED),
            reason=clean.get("reason"),
        )
    )

    # Overall campaign status: negative outcome OK.
    sci = [g.get("scientific_status") for g in gates]
    if GATE_FAIL in sci:
        overall = "NEGATIVE"
    elif all(s in (GATE_PASS, GATE_BLOCKED, GATE_UNRESOLVED) for s in sci) and GATE_PASS in sci:
        overall = "MIXED_PARTIAL"
    else:
        overall = "UNRESOLVED"

    decision = {
        "schema": SCHEMA,
        "version": VERSION,
        "overall_scientific_status": overall,
        "note": (
            "scientific_status is distinct from execution_state. "
            "A BLOCKED/NOT_EXECUTED gate is never promoted to PASS. "
            "Negative joint geometry outcome is an allowed protocol result."
        ),
        "gates": gates,
        "dual_parents_preserved": (geom.get("dual_parents") or {}).get("merged_into_single_best") is False,
        "eqmult_best": eq.get("best_intermediate"),
        "geometry_elapsed_s": geom.get("elapsed_s"),
        "hydro_elapsed_s": hydro.get("elapsed_s"),
    }
    jdump(OUT / "decision" / "STATUS.json", decision)
    jdump(OUT / "gates" / "gate_registry.json", {"gates": gates})
    print(f"decision overall={overall} gates={len(gates)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
