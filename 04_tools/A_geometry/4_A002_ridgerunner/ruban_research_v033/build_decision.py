"""Decision, gate registry, and STATUS from files this run wrote."""

from __future__ import annotations

import math

from .constants import CHI_KKT_MAX, EXEC_EXECUTED, GATE_FAIL, GATE_PASS, GATE_UNRESOLVED, SCHEMA, TOL_COMPLEMENTARY_SLACK_REL, TOL_DUAL_FEAS, TOL_PRIMAL_FEAS_REL, VERSION
from .paths import OUT
from .records import jdump, jload, make_gate


def _num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def main() -> int:
    c00 = jload(OUT / "experiments" / "C00" / "result.json") or {}
    c01 = jload(OUT / "experiments" / "C01" / "result.json") or {}
    hydro = jload(OUT / "hydrodynamics" / "hydro_summary.json") or {}
    hydro_gates = (jload(OUT / "hydrodynamics" / "hydro_gates.json") or {}).get("gates") or []
    eq = jload(OUT / "audit" / "eqmult_source_and_runtime.json") or {}
    build = jload(OUT / "audit" / "eqmult_build.json") or {}
    q = jload(OUT / "experiments" / "eqmult_q_series.json") or {}
    joints = jload(OUT / "experiments" / "joints_summary.json") or {}
    thick = jload(OUT / "audit" / "full_thickness.json") or {}
    audit = c00.get("audit") or {}
    chi = _num(audit.get("chi_original"))
    native = _num(audit.get("native_residual"))
    sets_complete = ((audit.get("completeness") or {}).get("sets_complete"))
    min_agree = ((audit.get("completeness") or {}).get("min_distance_agrees"))
    primary = (c00.get("active_set") or {}).get("primary") or {}
    gates = []
    if chi is None:
        kkt_status, kkt_exec = GATE_UNRESOLVED, "NOT_EXECUTED"
    elif audit.get("contact_status") != "CONTACTS_DETECTED":
        kkt_status, kkt_exec = GATE_UNRESOLVED, EXEC_EXECUTED
    elif chi <= CHI_KKT_MAX:
        kkt_status, kkt_exec = GATE_PASS, EXEC_EXECUTED
    else:
        kkt_status, kkt_exec = GATE_FAIL, EXEC_EXECUTED
    gates.append(make_gate(
        gate_id="G_KKT", description="T05 original-objective stationarity with v033 minrad",
        scientific_status=kkt_status, execution_state=kkt_exec, candidate_id="T05_full",
        measured=chi, threshold=CHI_KKT_MAX,
        reason="Contact-set completeness is a separate gate. Min-distance agreement is not this gate.",
    ))
    gates.append(make_gate(
        gate_id="G_CONTACT_COMPLETENESS",
        description="Full strut and MinRad set match, including missing and extra contacts",
        scientific_status=GATE_PASS if sets_complete else GATE_FAIL if sets_complete is False else GATE_UNRESOLVED,
        execution_state=EXEC_EXECUTED if audit.get("completeness") else "NOT_EXECUTED",
        candidate_id="T05_full",
        measured={"sets_complete": sets_complete, "min_distance_agrees": min_agree},
        reason="min_distance_agrees is reported beside sets_complete and does not replace it",
    ))
    gates.append(make_gate(
        gate_id="G_ACTIVE_SET_PRIMARY",
        description="Active set at the frozen activation tolerance, not at the tol with the smallest chi",
        scientific_status=GATE_UNRESOLVED if primary.get("kkt_columns_capped") or not primary else GATE_PASS,
        execution_state=EXEC_EXECUTED if primary else "NOT_EXECUTED",
        candidate_id="T05_full",
        measured={"chi": primary.get("chi_complete"), "tol": (c00.get("active_set") or {}).get("primary_tol"),
                  "min_chi_tol_not_used": (c00.get("active_set") or {}).get("min_chi_tol")},
        threshold=(c00.get("active_set") or {}).get("primary_tol"),
        reason="The frozen tolerance is the active set. argmin chi was " + str((c00.get("active_set") or {}).get("min_chi_tol")) + " and was not selected.",
    ))
    gates.append(make_gate(
        gate_id="G_COMPLEMENTARY_SLACKNESS",
        description="Dimensionless complementary slackness and primal feasibility at the frozen active set",
        scientific_status=(
            GATE_UNRESOLVED if not primary else
            GATE_PASS if primary.get("cs_within_tol") and primary.get("primal_within_tol") and primary.get("dual_within_tol")
            else GATE_FAIL
        ),
        execution_state=EXEC_EXECUTED if primary else "NOT_EXECUTED",
        candidate_id="T05_full",
        measured={"max_cs": primary.get("max_cs"), "primal_max_violation": primary.get("primal_max_violation"),
                  "dual_min_lambda": primary.get("dual_min_lambda")},
        threshold={"cs": TOL_COMPLEMENTARY_SLACK_REL, "primal": TOL_PRIMAL_FEAS_REL, "dual": TOL_DUAL_FEAS},
        reason="These tolerances were frozen before the ladder. A looser tol is not substituted to make the residual pass.",
    ))
    gates.extend(hydro_gates)
    scalar = (audit.get("G_JOINT_SCALAR") or {}).get("scientific_status") or GATE_UNRESOLVED
    local = (audit.get("G_JOINT_LOCAL_CERTIFICATION") or {}).get("scientific_status") or GATE_UNRESOLVED
    gates.append(make_gate(
        gate_id="G_JOINT_SCALAR", description="T05 scalar joint gate",
        scientific_status=scalar, execution_state=EXEC_EXECUTED if audit else "NOT_EXECUTED",
        candidate_id="T05_full", measured={"chi": chi, "edge_ratio": audit.get("edge_ratio"), "edge_cv": audit.get("edge_cv")},
    ))
    gates.append(make_gate(
        gate_id="G_JOINT_LOCAL_CERTIFICATION", description="T05 local certification",
        scientific_status=local, execution_state=EXEC_EXECUTED if audit else "NOT_EXECUTED",
        candidate_id="T05_full",
        reason="Writhe is not an isotopy certificate, so topology remains unresolved unless a certificate was stored.",
    ))
    best = None
    for row in joints.get("runs") or []:
        if row.get("S") is None:
            continue
        if best is None or float(row["S"]) < float(best["S"]):
            best = row
    q_rows = [r for r in (q.get("rows") or []) if r.get("S") is not None]
    q_best = min(q_rows, key=lambda r: float(r["S"])) if q_rows else None
    native_build = jload(OUT / "audit" / "native_thickness_build.json") or {}
    decision = {
        "schema": SCHEMA,
        "version": VERSION,
        "conclusion_status": "NEGATIVE_IN_SCANNED_REGIME" if local != GATE_PASS else "LOCAL_CANDIDATE",
        "status_note": (
            f"T05 chi={chi}. Ruban Thi={((thick.get('ruban') or {}).get('Thi_full'))}. "
            f"T05 Thi={audit.get('Thi_full')}. scale={c01.get('scale_factor_s')}. "
            f"protocol_C_ratio={hydro.get('protocol_C_ratio')}. local={local}."
        ),
        "unresolved_text": "Topology is not certified by writhe. Full polish and N600 were not started unless a smoke cleared the frozen promotion test.",
        "answers": {
            "chi_T05": chi,
            "native_residual_T05": native,
            "abs_diff": None if chi is None or native is None else abs(chi - native),
            "Thi_ruban": (thick.get("ruban") or {}).get("Thi_full"),
            "Thi_T05": audit.get("Thi_full"),
            "Thi_T05_limiting": audit.get("limiting"),
            "sets_complete": sets_complete,
            "min_distance_agrees": min_agree,
            "active_set_primary_tol": (c00.get("active_set") or {}).get("primary_tol"),
            "active_set_primary_chi": primary.get("chi_complete"),
            "active_set_min_chi_tol_not_used": (c00.get("active_set") or {}).get("min_chi_tol"),
            "scale_factor_s": c01.get("scale_factor_s"),
            "fixed_radius_chi": c01.get("fixed_radius_chi"),
            "scale_invariant_chi": c01.get("scale_invariant_chi"),
            "fixed_radius_feasible": c01.get("fixed_radius_feasible"),
            "eq_source_wipe": (eq.get("source") or {}).get("source_defect_wipe"),
            "eq_runtime_wipe": (eq.get("runtime") or {}).get("wipe_confirmed_by_geometry_hash"),
            "eq_patch_built": build.get("built"),
            "eq_production_overwritten": build.get("production_overwritten"),
            "native_thickness_built": native_build.get("built"),
            "protocol_C_ratio": hydro.get("protocol_C_ratio"),
            "quadrature_pass": hydro.get("quadrature_pass"),
            "segment_pass": hydro.get("segment_pass"),
            "best_joint": best,
            "best_q": q_best,
            "local_certification": local,
        },
    }
    jdump(OUT / "decision" / "research_decision.json", decision)
    jdump(OUT / "gates" / "gate_registry.json", {"gates": gates})
    lines = [
        decision["conclusion_status"],
        f"chi_T05={chi}",
        f"Thi_ruban={decision['answers']['Thi_ruban']}",
        f"Thi_T05={decision['answers']['Thi_T05']}",
        f"scale_factor_s={decision['answers']['scale_factor_s']}",
        f"fixed_radius_chi={decision['answers']['fixed_radius_chi']}",
        f"scale_invariant_chi={decision['answers']['scale_invariant_chi']}",
        f"sets_complete={sets_complete}",
        f"min_distance_agrees={min_agree}",
        f"eq_patch_built={build.get('built')}",
        f"protocol_C_ratio={hydro.get('protocol_C_ratio')}",
        f"quadrature_pass={hydro.get('quadrature_pass')}",
        f"best_joint={best}",
        f"native_thickness_built={native_build.get('built')}",
    ]
    (OUT / "STATUS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
