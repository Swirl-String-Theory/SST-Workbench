"""Dual-field geometry decision: certification status vs research strategy."""

from __future__ import annotations

from typing import Any

from ruban_research_v035.constants import (
    CHI_KKT_MAX,
    EDGE_CV_MAX,
    EDGE_RATIO_MAX,
    EPS_ROP_MAX,
    GILBERT_ROP_RAD_3_1,
)
from ruban_research_v035.hashutil import dump_json
from ruban_research_v035.paths import OUTPUTS, ensure_out_dirs


def local_canon_pass(candidate: dict[str, Any]) -> tuple[bool, list[str]]:
    fails = []
    chi = candidate.get("chi_complete")
    ratio = candidate.get("edge_ratio")
    cv = candidate.get("edge_cv")
    rop = candidate.get("rop_rad")
    if chi is None or float(chi) > CHI_KKT_MAX:
        fails.append("chi")
    if ratio is None or float(ratio) > EDGE_RATIO_MAX:
        fails.append("edge_ratio")
    if cv is None or float(cv) > EDGE_CV_MAX:
        fails.append("edge_cv")
    if rop is not None and abs(float(rop) - GILBERT_ROP_RAD_3_1) / GILBERT_ROP_RAD_3_1 > EPS_ROP_MAX:
        fails.append("rop_rel")
    # All applicable gates must refer to the same candidate geometry.
    return (not fails), fails


def decide(
    *,
    candidates: list[dict[str, Any]],
    f06_executed: bool,
    f06_blocked_missing: bool,
    controlled_conflict: bool | None,
    meaningful_progress: bool,
    remaining_cert_task: str | None,
) -> dict[str, Any]:
    """Independent fields — no generic otherwise→FROZEN for unresolved science."""
    certified = None
    for c in candidates:
        ok, fails = local_canon_pass(c)
        if ok:
            certified = c
            break

    if certified is not None:
        cert_status = "CERTIFIED_LOCAL"
    else:
        cert_status = "NOT_CERTIFIED"

    if f06_blocked_missing:
        strategy = "GEOMETRY_DECISION_UNRESOLVED"
        rationale = "Missing or inconclusive evidence prevents a justified decision (e.g. F06 prerequisites)."
    elif meaningful_progress and remaining_cert_task:
        strategy = "GEOMETRY_CERTIFICATION_CONTINUE"
        rationale = f"Meaningful progress above uncertainty; remaining task: {remaining_cert_task}"
    elif controlled_conflict is True:
        strategy = "GEOMETRY_REFORMULATION_REQUIRED"
        rationale = "Controlled experiments support investigating a different mathematical formulation."
    elif controlled_conflict is False and f06_executed and not meaningful_progress:
        strategy = "GEOMETRY_RESEARCH_FROZEN"
        rationale = "Expected value of further Ridgerunner work insufficient relative to cost."
    elif controlled_conflict is None or not f06_executed:
        strategy = "GEOMETRY_DECISION_UNRESOLVED"
        rationale = "Inconclusive or incomplete controlled comparison; not classified as frozen."
    else:
        strategy = "GEOMETRY_DECISION_UNRESOLVED"
        rationale = "Evidence insufficient for FROZEN or CONTINUE; unresolved."

    doc = {
        "geometry_certification_status": cert_status,
        "research_strategy_decision": strategy,
        "rationale": rationale,
        "certified_candidate_id": None if certified is None else certified.get("id"),
        "impossibility_claimed": False,
        "canon_thresholds_changed": False,
        "gilbert_ref": GILBERT_ROP_RAD_3_1,
    }
    ensure_out_dirs()
    dump_json(OUTPUTS / "geometry_final" / "geometry_final_decision.json", doc)
    return doc
