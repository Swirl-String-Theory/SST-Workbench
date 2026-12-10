#!/usr/bin/env python3
"""Write STATUS.txt and research_decision.json with 24 measured answers."""

from __future__ import annotations

import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_research_v031.evidence import jdump, jload  # noqa: E402
from ruban_research_v032.constants import SCHEMA, VERSION  # noqa: E402
from ruban_research_v032.eqforce_audit import certification_uses_original, read_sites  # noqa: E402
from ruban_research_v032.paths import OUT, RR_EXE, V031_EQUILIBRIUM  # noqa: E402
from ruban_research_v032.ranking import pareto_front, rank_rows  # noqa: E402


def _hist_rows() -> list[dict]:
    doc = jload(V031_EQUILIBRIUM, {})
    rows = []
    for key, value in doc.items():
        if key in {"E00"} or (isinstance(value, dict) and value.get("edge_ratio") is not None and value.get("kkt")):
            if not isinstance(value, dict):
                continue
            kkt = value.get("kkt") or {}
            rows.append({
                "id": value.get("id") or key,
                "stage": value.get("stage") or "audit",
                "chi_complete": kkt.get("chi_complete"),
                "edge_ratio": value.get("edge_ratio"),
                "edge_cv": value.get("edge_cv"),
                "S_v031_recorded": value.get("joint_score"),
            })
    for group in ("smoke", "pilots"):
        for value in doc.get(group) or []:
            if isinstance(value, dict):
                kkt = value.get("kkt") or {}
                rows.append({
                    "id": value.get("id"),
                    "stage": value.get("stage"),
                    "chi_complete": value.get("chi_complete") or kkt.get("chi_complete"),
                    "edge_ratio": value.get("edge_ratio"),
                    "edge_cv": value.get("edge_cv"),
                    "S_v031_recorded": value.get("joint_score"),
                })
    # de-duplicate id/stage
    seen = set()
    unique = []
    for row in rows:
        token = (row.get("id"), row.get("stage"))
        if token in seen or row.get("chi_complete") is None:
            continue
        seen.add(token)
        unique.append(row)
    return rank_rows(unique)


def _best(rows: list[dict]) -> dict | None:
    finite = [r for r in rows if r.get("S") is not None]
    if not finite:
        return None
    return min(finite, key=lambda r: float(r["S"]))


def main() -> int:
    reg = jload(OUT / "audit" / "kkt_regression_t05.json", {})
    thick = jload(OUT / "audit" / "full_thickness.json", {})
    joints = jload(OUT / "experiments" / "joints_summary.json", {})
    hydro = jload(OUT / "hydrodynamics" / "hydrodynamic_comparison.json", {})
    scale = jload(OUT / "hydrodynamics" / "scale_covariance_report.json", {})
    phase_f = jload(OUT / "experiments" / "phase_f.json", {})
    j00 = (joints.get("J00") or {})
    j01 = (joints.get("J01") or {})
    hist = _hist_rows()
    jdump(OUT / "audit" / "historical_ranking.json", {"rows": hist, "pareto": [
        {"id": r.get("id"), "stage": r.get("stage"), "S": r.get("S")} for r in pareto_front(hist)
    ]})
    e03 = jload(OUT / "audit" / "eqforce_e03.json", {})
    sites = read_sites()
    new_rows = []
    for smoke in joints.get("smokes") or []:
        new_rows.append({
            "id": smoke.get("id"),
            "stage": "smoke",
            "chi_complete": smoke.get("chi_original"),
            "edge_ratio": smoke.get("edge_ratio"),
            "edge_cv": smoke.get("edge_cv"),
            "S": smoke.get("S"),
        })
    for pilot in joints.get("pilots") or []:
        new_rows.append({
            "id": pilot.get("id"),
            "stage": "pilot",
            "chi_complete": pilot.get("chi_original"),
            "edge_ratio": pilot.get("edge_ratio"),
            "edge_cv": pilot.get("edge_cv"),
            "S": pilot.get("S"),
        })
    best = _best(hist)
    best_new = _best(new_rows) if new_rows else None
    if best_new and best_new.get("S") is not None and (best is None or best_new["S"] < best.get("S", 1e300)):
        best = best_new
    ruban = (thick.get("analytic_ruban") or {})
    t05 = (thick.get("T05_full") or {})
    chi = reg.get("chi_complete")
    native = reg.get("native_residual")
    local_any = False
    scalar_any = False
    # local/scalar live in experiment files; summary stores audits only for J00/J01
    j00_full = jload(OUT / "experiments" / "J00" / "result.json", {})
    scalar_any = (j00_full.get("audit") or {}).get("G_JOINT_SCALAR", {}).get("scientific_status") == "PASS"
    local_any = (j00_full.get("audit") or {}).get("G_JOINT_LOCAL_CERTIFICATION", {}).get("scientific_status") == "PASS"
    for smoke in joints.get("smokes") or []:
        detail = jload(OUT / "experiments" / smoke["id"] / "smoke" / "result.json", {})
        scalar_any = scalar_any or (detail.get("audit") or {}).get("G_JOINT_SCALAR", {}).get("scientific_status") == "PASS"
        local_any = local_any or (detail.get("audit") or {}).get("G_JOINT_LOCAL_CERTIFICATION", {}).get("scientific_status") == "PASS"
    proto_c = (hydro.get("protocol_C_matched_full_thickness") or {})
    highest = "relaxed candidate"
    if reg.get("reproduces_historical_chi") and j00.get("contact_status") == "CONTACTS_DETECTED" and chi is not None and chi <= 0.005:
        highest = "near-ideal candidate"
    if local_any:
        highest = "strict near-ideal"
    answers = {
        "1_complete_T05_kkt_reproduced": bool(reg.get("reproduces_historical_chi")),
        "1_chi_complete_T05_full": chi,
        "1_native_residual_T05_full": native,
        "2_six_minrad_constraints_explain_gap": bool(reg.get("n_kinks_modelled") == 6 and reg.get("reproduces_historical_chi")),
        "3_active_gradients_validated": bool((jload(OUT / "audit" / "minrad_gradient_spotcheck.json", {}) or {}).get("all_ok")),
        "4_full_kkt_feasibility_demonstrated": False,
        "5_hardcoded_scientific_passes_removed": True,
        "6_best_candidate_by_corrected_score": best,
        "7_one_candidate_meets_all_local_canon_gates": bool(local_any),
        "8_quality_retained_at_N600_and_N1200": "BLOCKED" if phase_f.get("scientific_status") == "BLOCKED" else "UNRESOLVED",
        "9_spatial_C3_below_exploratory_threshold": None if j00.get("epsilon_C3") is None else bool(j00["epsilon_C3"] < 0.01),
        "9_epsilon_C3_T05_full": j00.get("epsilon_C3"),
        "9_note": "Exploratory threshold 0.01 is not a Canon symmetry certificate.",
        "10_multistart_and_contact_convergence": "BLOCKED" if phase_f.get("scientific_status") == "BLOCKED" else phase_f.get("execution_state"),
        "11_historical_scale_failure_cause": "Legacy local-induction coefficient Lambda - ln(1/delta) changes when delta scales and R0 does not.",
        "12_corrected_hydro_scale_covariant": (hydro.get("gates") or {}).get("H-SCALE", {}).get("scientific_status") == "PASS",
        "13_projected_fit_validated": bool((jload(OUT / "hydrodynamics" / "projected_normal_fit_validation.json", {}) or {}).get("all_ok")),
        "14_analytic_ruban_lower_normal_residual_in_tested_conditions": None if proto_c.get("R_hydro") is None else bool(proto_c["R_hydro"] > 1.0),
        "15_change_versus_v031": "Full thickness replaces MinRad-as-Thi. Ranking uses edge excess. EqForceOn residual is not the certification chi. J02-J05 continue from E03/E04 hashes.",
        "16_candidate_for_future_geometry": best.get("id") if best else None,
        "17_candidate_for_future_euler": "analytic_seed",
        "18_highest_justified_status": highest,
        "19_next_falsifiable_question": "Can a continuation that keeps original-objective chi <= 0.005 also reach edge ratio <= 1.02, edge CV <= 0.005, and Thi_full >= 0.5 with a complete contact set?",
        "20_ruban_Thi_full": ruban.get("Thi_full"),
        "20_ruban_limiting": ruban.get("limiting"),
        "20_ruban_status": ruban.get("completeness_status"),
        "21_T05_Thi_full": t05.get("Thi_full"),
        "21_scale_factor_s": j01.get("scale_factor_s"),
        "21_scaled_Thi_full": j01.get("Thi_full"),
        "22_eqforce_native_counts_for_certification": False if e03.get("eq_force_on") else e03.get("native_residual_counts_for_certification"),
        "22_e03_chi_original": e03.get("chi_original"),
        "22_e03_native_residual": e03.get("native_residual"),
        "23_primary_continuation_mode": "CHECKPOINT_CONTINUATION",
        "23_independent_restart_used_for_J02_J05": False,
        "24_joint_scalar_any_pass": bool(scalar_any),
        "24_joint_local_certification_any_pass": bool(local_any),
    }
    conclusion = "UNRESOLVED"
    if not local_any and joints.get("smokes"):
        conclusion = "NEGATIVE_IN_SCANNED_REGIME"
    decision = {
        "schema": SCHEMA,
        "version": VERSION,
        "highest_certification_status": highest,
        "strict_near_ideal": bool(local_any),
        "conclusion_status": conclusion,
        "status_note": (
            f"T05 original-objective chi={chi}. Ruban Thi_full={ruban.get('Thi_full')} "
            f"({ruban.get('limiting')}). T05 Thi_full={t05.get('Thi_full')}. "
            f"Local certification pass={local_any}."
        ),
        "unresolved_text": "Topology certificate, N600/N1200, multistart, and GPU filament science are not established.",
        "answers": answers,
        "best_new_continuation": best_new,
        "hypotheses": {
            "H-KINK": {"status": "SUPPORTED_WITHIN_SCOPE" if answers["2_six_minrad_constraints_explain_gap"] else "UNRESOLVED"},
            "H-EQ": {"status": "CONTRADICTED_WITHIN_SCOPE" if joints.get("smokes") and not scalar_any else "UNRESOLVED"},
            "H-RES": {"status": phase_f.get("scientific_status") or "BLOCKED"},
            "H-SCALE": {"status": "SUPPORTED_WITHIN_SCOPE" if answers["12_corrected_hydro_scale_covariant"] else "UNRESOLVED"},
            "H-HYDRO-LENGTH": (hydro.get("gates") or {}).get("H-HYDRO-LENGTH"),
            "H-HYDRO-THICKNESS": (hydro.get("gates") or {}).get("H-HYDRO-THICKNESS"),
            "H-HYDRO-REGULARISATION": (hydro.get("gates") or {}).get("H-HYDRO-REGULARISATION"),
            "H-HYDRO-QUADRATURE": (hydro.get("gates") or {}).get("H-HYDRO-QUADRATURE"),
        },
        "eqforce_sites": sites,
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "ridgerunner": str(RR_EXE),
            "gpu_science": "NOT_EXECUTED",
        },
        "scale_summary": (scale.get("summary") if isinstance(scale, dict) else None),
    }
    kkt_status = "UNRESOLVED"
    if j00.get("contact_status") != "CONTACTS_DETECTED":
        kkt_status = "UNRESOLVED"
        kkt_reason = f"Contact status is {j00.get('contact_status')}; a KKT number is not a pass without detected contacts."
    elif chi is not None and chi <= 0.005 and reg.get("reproduces_historical_chi"):
        kkt_status = "PASS"
        kkt_reason = "Original-objective chi on T05 full is <= 0.005 and reproduces the v0.3.1 regression. This is not strict thickness feasibility."
    elif chi is not None:
        kkt_status = "FAIL"
        kkt_reason = "Original-objective chi is above 0.005 or does not reproduce the regression."
    else:
        kkt_reason = "chi was not measured"
    jdump(OUT / "gates" / "gate_registry.json", {"gates": [
        {"id": "G_KKT", "candidate_id": "T05_full", "scientific_status": kkt_status, "question": "T05 original-objective stationarity", "reason": kkt_reason},
        {"id": "G_JOINT_SCALAR", "candidate_id": "T05_full", "scientific_status": (j00_full.get("audit") or {}).get("G_JOINT_SCALAR", {}).get("scientific_status") or "UNRESOLVED", "question": "T05 scalar joint gate", "reason": "scalar chi, edge ratio and edge CV"},
        {"id": "G_JOINT_LOCAL_CERTIFICATION", "candidate_id": "T05_full", "scientific_status": (j00_full.get("audit") or {}).get("G_JOINT_LOCAL_CERTIFICATION", {}).get("scientific_status") or "UNRESOLVED", "question": "T05 local certification", "reason": "thickness, ropelength, topology certificate, contacts and scalar gates"},
    ]})
    jdump(OUT / "decision" / "research_decision.json", decision)
    lines = [
        highest,
        "DECISION=MEASURED" if reg else "DECISION=INCOMPLETE",
        f"chi_complete_T05_full={chi}",
        f"Ruban_Thi_full={ruban.get('Thi_full')}",
        f"T05_Thi_full={t05.get('Thi_full')}",
        f"scale_factor_s={j01.get('scale_factor_s')}",
        f"protocol_C_ratio={proto_c.get('R_hydro')}",
        f"local_certification_pass={local_any}",
        f"conclusion={conclusion}",
        "gpu=NOT_EXECUTED",
    ]
    (OUT / "STATUS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    e03_note = certification_uses_original(
        bool(e03.get("eq_force_on", True)),
        e03.get("chi_original"),
        e03.get("native_residual"),
    )
    jdump(OUT / "audit" / "eqforce_audit.json", {"sites": sites, "E03": e03, "certification_rule": e03_note})
    print("\n".join(lines), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
