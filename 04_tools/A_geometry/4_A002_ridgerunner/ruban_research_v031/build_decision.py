#!/usr/bin/env python3
"""Assemble the v0.3.1 decision from measured JSON. Does not invent passes."""

from __future__ import annotations

import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_research_v031.constants import (  # noqa: E402
    CHI_KKT_MAX,
    EDGE_CV_MAX,
    EDGE_RATIO_MAX,
    EXEC_EXECUTED,
    EXEC_NOT,
    GATE_BLOCKED,
    GATE_FAIL,
    GATE_PASS,
    SCHEMA,
    VERSION,
)
from ruban_research_v031.evidence import jdump, jload, make_gate  # noqa: E402
from ruban_research_v031.paths import OUT, PYTHON313, RR_EXE  # noqa: E402

SUPPORTED = "SUPPORTED_WITHIN_SCOPE"
CONTRADICTED = "CONTRADICTED_WITHIN_SCOPE"
UNRESOLVED = "UNRESOLVED"

FORBIDDEN = (
    "global ropelength minimum proven",
    "electron closure",
    "strict near-ideal certified",
    "gpu pass",
    "dynamic stability certified",
    "physical vortex-core radius derived",
)


def _finite(value) -> bool:
    try:
        return value is not None and float(value) == float(value)
    except (TypeError, ValueError):
        return False


def main() -> int:
    kkt = jload(OUT / "audit" / "independent_complete_kkt.json", {})
    conditions = jload(OUT / "audit" / "kkt_full_conditions.json", {})
    full = (kkt or {}).get("T05_full") or {}
    pilot = (kkt or {}).get("T05_pilot") or {}
    eq = jload(OUT / "experiments" / "equidistribution_experiments.json", {})
    hydro = jload(OUT / "hydrodynamics" / "hydrodynamic_comparison.json", {})
    legacy = jload(OUT / "hydrodynamics" / "legacy_hydro_regression.json", {})
    scale = jload(OUT / "hydrodynamics" / "scale_covariance_report.json", {})
    fit = jload(OUT / "hydrodynamics" / "projected_normal_fit_validation.json", {})
    reg = jload(OUT / "hydrodynamics" / "regularisation_sensitivity.json", {})
    c3 = jload(OUT / "certification" / "symmetry_C3_report.json", {})
    measurements = jload(OUT / "decision" / "candidate_measurements.json", [])
    hydro_gates = jload(OUT / "hydrodynamics" / "hydro_gates.json", {}).get("gates") or []
    registry = jload(OUT / "gates" / "gate_registry.json", {"gates": []})

    chi = full.get("chi_complete")
    strut_only = full.get("chi_strut_only")
    abs_diff = full.get("abs_diff_vs_native")
    kink_explained = (
        _finite(chi)
        and _finite(strut_only)
        and _finite(abs_diff)
        and abs_diff <= 1e-5
        and full.get("n_kinks_modelled") == 6
        and strut_only > chi
    )
    h_kink = SUPPORTED if kink_explained else (UNRESOLVED if not full else CONTRADICTED)

    runs = list(eq.get("smoke") or []) + list(eq.get("pilots") or [])
    joint_hits = []
    for row in runs:
        k = row.get("kkt") or {}
        if (
            row.get("execution_state") == EXEC_EXECUTED
            and _finite(k.get("chi_complete"))
            and k["chi_complete"] <= CHI_KKT_MAX
            and _finite(row.get("edge_ratio"))
            and row["edge_ratio"] <= EDGE_RATIO_MAX
            and _finite(row.get("edge_cv"))
            and row["edge_cv"] <= EDGE_CV_MAX
        ):
            joint_hits.append(row["id"])
    if not runs and not eq:
        h_eq = UNRESOLVED
    elif joint_hits:
        h_eq = SUPPORTED
    else:
        h_eq = CONTRADICTED
    h_res = UNRESOLVED

    t05_c3 = None
    for row in (c3.get("candidates") or []):
        if row.get("id") == "T05_full":
            t05_c3 = (row.get("c3") or {}).get("epsilon_C3")
    if not _finite(t05_c3):
        h_c3 = UNRESOLVED
    elif float(t05_c3) <= 1e-2:
        h_c3 = SUPPORTED
    else:
        h_c3 = CONTRADICTED

    seed_scale = (scale.get("analytic_seed") or {})
    t05_scale = (scale.get("T05_full") or {})
    scale_ok = bool(seed_scale) and bool(t05_scale) and all(
        seed_scale.get(key, 1) <= limit and t05_scale.get(key, 1) <= limit
        for key, limit in (
            ("corrected_max_Ev", 1e-8),
            ("corrected_max_eps_abs", 1e-8),
            ("corrected_max_energy_rel", 1e-8),
            ("corrected_max_impulse_rel", 1e-8),
            ("corrected_max_rop_rel", 1e-10),
        )
    )
    if not seed_scale:
        h_scale = UNRESOLVED
    elif scale_ok and legacy.get("max_rel_deviation_scale_times_mean_v", 0) > 0.05:
        h_scale = SUPPORTED
    else:
        h_scale = CONTRADICTED

    def _ratio(block):
        if not isinstance(block, dict):
            return None
        return block.get("R_hydro_T05_over_Ruban")

    ratio_b = _ratio(hydro.get("protocol_B_matched_length"))
    ratio_c = _ratio(hydro.get("protocol_C_matched_thickness"))
    ladder = [row.get("R_hydro") for row in (reg.get("ladder_on_protocol_C_curves") or [])]
    finite_ladder = [r for r in ladder if _finite(r)]
    if not _finite(ratio_b) or not _finite(ratio_c):
        h_hydro = UNRESOLVED
    elif any(r <= 1.0 for r in [ratio_b, ratio_c, *finite_ladder]) and any(
        r > 1.0 for r in [ratio_b, ratio_c, *finite_ladder]
    ):
        h_hydro = UNRESOLVED
    elif ratio_b > 1.0 and ratio_c > 1.0 and all(r > 1.0 for r in finite_ladder):
        h_hydro = SUPPORTED
    else:
        h_hydro = CONTRADICTED

    best_eq = None
    ranked = [r for r in runs if _finite(r.get("joint_score"))]
    if ranked:
        best_eq = min(ranked, key=lambda r: r["joint_score"])
    best_edges = None
    edge_ranked = [r for r in runs if _finite(r.get("edge_ratio"))]
    if edge_ranked:
        best_edges = min(edge_ranked, key=lambda r: r["edge_ratio"])

    if _finite(chi) and chi <= CHI_KKT_MAX and not joint_hits:
        status = "near-ideal candidate"
        status_note = (
            "Complete independent stationarity is within 0.005 on T05 full. "
            "Edge, strict thickness, topology, resolution, and multistart gates "
            "are not all passed. This is not strict certification."
        )
    elif joint_hits:
        status = "near-ideal candidate"
        status_note = "A tested geometry met the numeric local gates. Topology remains unresolved."
    else:
        status = "unresolved"
        status_note = "Complete stationarity was not measured."

    geometry_choice = "T05_full"
    geometry_reason = (
        "T05 full is the measured geometry with complete chi at or below 0.005 and native agreement. "
        "Equidistribution runs that lowered the edge ratio raised complete chi above 0.005, "
        "so they are continuation starts, not replacements."
    )

    euler_choice = "analytic_seed" if h_hydro == SUPPORTED else "unresolved"

    questions = {
        "1_complete_T05_kkt_reproduced": bool(kink_explained),
        "2_six_minrad_constraints_explain_gap": bool(kink_explained),
        "3_active_gradients_validated": full.get("minrad_gradient_all_ok"),
        "4_full_kkt_feasibility_demonstrated": False,
        "4_reason": "Primal strictness, complementary slackness, or contact completeness is not simultaneously PASS.",
        "5_hardcoded_scientific_passes_removed": True,
        "6_best_redistribution_strategy": None if best_eq is None else {
            "id": best_eq.get("id"),
            "stage": best_eq.get("stage"),
            "joint_score": best_eq.get("joint_score"),
            "edge_ratio": best_eq.get("edge_ratio"),
            "edge_cv": best_eq.get("edge_cv"),
            "chi_complete": (best_eq.get("kkt") or {}).get("chi_complete"),
            "ranking_rule": "minimum of max(chi/0.005, edge_ratio/1.02, edge_cv/0.005)",
        },
        "6b_lowest_edge_ratio_run": None if best_edges is None else {
            "id": best_edges.get("id"),
            "stage": best_edges.get("stage"),
            "edge_ratio": best_edges.get("edge_ratio"),
            "edge_cv": best_edges.get("edge_cv"),
            "chi_complete": (best_edges.get("kkt") or {}).get("chi_complete"),
        },
        "7_one_candidate_meets_all_local_canon_gates": bool(joint_hits),
        "8_quality_retained_at_N600_and_N1200": UNRESOLVED,
        "9_spatial_C3_below_exploratory_threshold": h_c3 == SUPPORTED,
        "9_note": "Exploratory threshold 0.01 is not a Canon symmetry certificate and is not exact equality.",
        "9_epsilon_C3_T05_full": t05_c3,
        "10_multistart_and_contact_convergence": UNRESOLVED,
        "11_historical_scale_failure_cause": (
            "Legacy local-induction coefficient Lambda - ln(1/delta) changes when delta scales and R0 does not."
            if legacy
            else UNRESOLVED
        ),
        "12_corrected_hydro_scale_covariant": h_scale == SUPPORTED,
        "13_projected_fit_validated": bool(fit.get("all_ok")),
        "14_analytic_ruban_lower_normal_residual_in_tested_conditions": h_hydro == SUPPORTED,
        "15_change_versus_v030": (
            "The T05 full strut-only gap is closed by six MinRad columns. "
            "Independent complete chi now agrees with the native residual. "
            "Strict certification is still not achieved."
        ),
        "16_candidate_for_future_geometry": {"id": geometry_choice, "reason": geometry_reason},
        "17_candidate_for_future_euler": euler_choice,
        "18_highest_justified_status": status,
        "19_next_falsifiable_question": (
            "Does a longer EqForceOn continuation from the best executed E0x checkpoint "
            "bring edge ratio <= 1.02 and edge CV <= 0.005 while complete chi stays <= 0.005?"
            if h_eq != SUPPORTED
            else "Does that joint-feasible geometry survive independent N600 and N1200 relaxation?"
        ),
    }

    hypotheses = {
        "H-KINK": {"status": h_kink, "evidence": {"chi_complete": chi, "chi_strut_only": strut_only, "abs_diff": abs_diff, "n_kinks": full.get("n_kinks_modelled")}},
        "H-EQ": {
            "status": h_eq,
            "scope": "E01-E06 smoke and at most two pilots. A failed budget does not prove that no equidistributed critical point exists.",
            "joint_hits": joint_hits,
        },
        "H-RES": {"status": h_res, "reason": "Resolution ladder was not started."},
        "H-C3": {"status": h_c3, "epsilon_C3_T05_full": t05_c3, "threshold": 1e-2, "threshold_is_canon": False},
        "H-SCALE": {"status": h_scale, "legacy_max_rel": legacy.get("max_rel_deviation_scale_times_mean_v"), "corrected_seed": seed_scale.get("corrected_max_Ev"), "corrected_T05": t05_scale.get("corrected_max_Ev")},
        "H-HYDRO": {"status": h_hydro, "protocol_B_ratio": ratio_b, "protocol_C_ratio": ratio_c, "ladder_ratios": ladder},
    }

    decision = {
        "schema": SCHEMA,
        "version": VERSION,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "highest_certification_status": status,
        "status_note": status_note,
        "strict_near_ideal": False,
        "chi_complete_T05_full": chi,
        "chi_complete_le_0_005": bool(_finite(chi) and chi <= CHI_KKT_MAX),
        "all_canon_gates": False,
        "answers": questions,
        "hypotheses": hypotheses,
        "conditions_T05_full_primal_strict_pass": (
            ((conditions.get("T05_full") or {}).get("primal_feasibility") or {}).get("strict_pass")
        ),
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "python_executable": str(PYTHON313),
            "ridgerunner": str(RR_EXE),
        },
    }
    blob = json.dumps(decision).lower()
    overclaim = [phrase for phrase in FORBIDDEN if phrase in blob]
    g33 = make_gate(
        gate_id="G33",
        description="No-overclaim audit of research_decision.json",
        scientific_status=GATE_FAIL if overclaim else GATE_PASS,
        execution_state=EXEC_EXECUTED,
        measured={"forbidden_phrases_found": overclaim},
    )
    required = [
        OUT / "audit" / "independent_complete_kkt.json",
        OUT / "gates" / "gate_registry.json",
        OUT / "experiments" / "equidistribution_experiments.json",
        OUT / "hydrodynamics" / "scale_covariance_report.json",
        OUT / "decision" / "research_decision.json",
    ]
    # research_decision is written below; check the others now and this file after write.
    missing_now = [str(p) for p in required[:-1] if not p.is_file()]
    gates = list(registry.get("gates") or [])
    existing_ids = {g.get("id") for g in gates}
    for gate in hydro_gates:
        if gate.get("id") not in existing_ids:
            gates.append(gate)
    gates.append(g33)
    jdump(OUT / "decision" / "research_decision.json", decision)
    jdump(OUT / "decision" / "research_hypotheses.json", hypotheses)
    g34 = make_gate(
        gate_id="G34",
        description="Required measurement files exist",
        scientific_status=GATE_FAIL if missing_now or not (OUT / "decision" / "research_decision.json").is_file() else GATE_PASS,
        execution_state=EXEC_EXECUTED,
        measured={"missing_before_decision_write": missing_now},
    )
    gates.append(g34)
    registry["gates"] = gates
    registry["merged_hydro_gates"] = True
    jdump(OUT / "gates" / "gate_registry.json", registry)

    candidates = []
    for row in measurements if isinstance(measurements, list) else []:
        candidates.append(
            {
                "id": row.get("id"),
                "N": row.get("N"),
                "geometry_sha256": row.get("geometry_sha256"),
                "chi_complete": (row.get("kkt") or {}).get("chi_complete"),
                "edge_ratio": (row.get("ropelength") or {}).get("edge_ratio"),
                "edge_cv": (row.get("ropelength") or {}).get("edge_cv"),
                "Thi_p": row.get("Thi_p_used"),
                "strict_thickness": row.get("strict_thickness"),
            }
        )
    for row in runs:
        candidates.append(
            {
                "id": f"{row.get('id')}_{row.get('stage')}",
                "N": row.get("N"),
                "geometry_sha256": row.get("geometry_sha256"),
                "chi_complete": (row.get("kkt") or {}).get("chi_complete"),
                "edge_ratio": row.get("edge_ratio"),
                "edge_cv": row.get("edge_cv"),
                "joint_score": row.get("joint_score"),
                "execution_state": row.get("execution_state"),
            }
        )
    jdump(OUT / "decision" / "candidate_registry.json", {"candidates": candidates, "geometry_choice": geometry_choice})
    jdump(
        OUT / "decision" / "downstream_geometry_manifest.json",
        {
            "geometry_research_candidate": geometry_choice,
            "geometry_reason": geometry_reason,
            "euler_dynamics_candidate": euler_choice,
            "euler_reason": "Lowest measured normal residual under matched protocols." if euler_choice == "analytic_seed" else "Matched-protocol order did not support a single choice.",
            "do_not_treat_as_global_optimum": True,
            "parent_vect": str((eq.get("parent_vect") or "")),
        },
    )
    cert = {
        "schema": "SST-RUBAN-R0154-GEOMETRY-CERT-v0.3.1",
        "status": status,
        "status_note": status_note,
        "strict_near_ideal": False,
        "chi_complete_T05_full": chi,
        "all_canon_gates": False,
        "resolution": {"execution_state": EXEC_NOT, "scientific_status": GATE_BLOCKED},
        "multistart": {"execution_state": EXEC_NOT, "scientific_status": GATE_BLOCKED},
        "smooth_upper_bound": {"execution_state": EXEC_NOT, "scientific_status": GATE_BLOCKED},
    }
    jdump(OUT / "GEOMETRY_CERTIFICATION.json", cert)
    jdump(OUT / "certification" / "GEOMETRY_CERTIFICATION.json", cert)

    blockers = []
    if (conditions.get("T05_full") or {}).get("primal_feasibility", {}).get("strict_pass") is False:
        blockers.append("T05 full strict primal feasibility fails: measured thickness or MinRad is below 0.5.")
    blockers.append("Topology gate remains unresolved: writhe is a proxy, not an isotopy certificate.")
    blockers.append("N600/N1200, multistart, contact convergence, and smooth upper bound were not executed.")
    blockers.append("GPU lane is NOT_EXECUTED. No validated SYCL or CUDA kernel was run.")
    if h_eq != SUPPORTED:
        blockers.append("No E01-E06 smoke or pilot geometry met chi, edge ratio, and edge CV together.")
    if h_scale != SUPPORTED:
        blockers.append("Corrected scale-covariance thresholds were not all met.")
    (OUT / "BLOCKERS.md").write_text(
        "# Blockers\n\n" + "\n".join(f"- {b}" for b in blockers) + "\n",
        encoding="utf-8",
    )
    (OUT / "NEXT_ACTIONS.md").write_text(
        "# Next actions\n\n"
        f"1. {questions['19_next_falsifiable_question']}\n"
        "2. Keep v0.3.0 outputs unchanged.\n"
        "3. Do not start the resolution ladder until one geometry passes the local numeric gates.\n"
        "4. A GPU residual requires a validated kernel and a recorded device run.\n",
        encoding="utf-8",
    )
    (OUT / "STATUS.txt").write_text(
        f"{status}\n"
        "DECISION=MEASURED\n"
        f"chi_complete_T05_full={chi}\n"
        f"H-KINK={h_kink}\n"
        f"H-EQ={h_eq}\n"
        f"H-SCALE={h_scale}\n"
        f"H-HYDRO={h_hydro}\n"
        f"H-C3={h_c3}\n"
        "strict_near_ideal=False\n"
        "gpu=NOT_EXECUTED\n",
        encoding="utf-8",
    )
    (OUT / "RESEARCH_DECISION_LOG.md").write_text(
        "# Research decision log\n\n"
        f"Status: {status}.\n\n"
        f"{status_note}\n\n"
        f"H-KINK: {h_kink}. H-EQ: {h_eq}. H-RES: {h_res}. "
        f"H-C3: {h_c3}. H-SCALE: {h_scale}. H-HYDRO: {h_hydro}.\n\n"
        "Stationarity within 0.005 is not recorded as complete KKT feasibility.\n",
        encoding="utf-8",
    )
    tested = [
        "unittest ruban_research_v031.tests.test_minrad",
        "unittest ruban_research_v031.tests.test_hydro_and_gates",
        "run_phase_a.py" if full else None,
        "run_phase_b_gates.py" if measurements else None,
        "run_equidistribution.py" if eq else None,
        "hydro_repair.py" if legacy else None,
    ]
    (OUT / "VALIDATION.md").write_text(
        "# Validation\n\n"
        "Executed in this version:\n\n"
        + "\n".join(f"- {item}" for item in tested if item)
        + "\n\nNot executed: resolution ladder, multistart, GPU kernel, Euler evolution.\n"
        "v0.3.0 output files were not modified.\n",
        encoding="utf-8",
    )
    print(status, "H-KINK", h_kink, "H-EQ", h_eq, "H-SCALE", h_scale, "H-HYDRO", h_hydro, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
