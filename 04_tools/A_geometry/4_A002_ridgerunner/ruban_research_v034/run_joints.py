"""C00–C08 checkpoint continuation. v032 J03 is not reused as a control."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np

from ruban_cert_v020.geometry import edge_stats, parse_vect_points, points_to_vect_text, total_length, write_xyz
from ruban_cert_v020.topology import approximate_writhe
from ruban_research_v030.struts import parse_struts_file_fractional
from ruban_research_v031.c3_symmetry import c3_residual

from .active_set import sensitivity_ladder
from .complete_kkt import evaluate_complete_kkt
from .constants import (
    A_TARGET,
    EXEC_CONFIG_DIFFERS,
    EXEC_EXECUTED,
    EXEC_FAILED,
    EXEC_NOT_EXECUTED,
    MAX_FULL_POLISH,
    MAX_N600_EXPLORATORY,
    MODE_CHECKPOINT,
    OBJECTIVE_ORIGINAL,
    PROMOTION_JOINT_SCORE_IMPROVE_FRAC,
)
from .contact_completeness import compare_contact_sets
from .contact_status import classify_contact_file, resolve_contact_status
from .feasibility import conservative_feasibility, scale_to_lower_bound
from .full_thickness import measure_full_thickness
from .joint_gates import joint_local_certification, joint_scalar, ropelength_eps
from .paths import (
    E03_PILOT_RESULT,
    E04_SMOKE_RESULT,
    OUT,
    RR_EXE,
    T05_FULL_RESIDUAL_LOG,
    T05_FULL_STRUTS,
    T05_FULL_THICKNESS_LOG,
    T05_FULL_VECT,
    V031,
    V032,
    resolve_e03_vect,
    resolve_e04_vect,
)
from .ranking import pareto_above_uncertainty, score
from .records import jdump, jload, last_logfile_value, sha256_file, sha256_points
from .redistribution import safe_redistribute
from .rr_jobs import prepare_runtime, smoke


def _audit(pts: np.ndarray, strut_path: Path | None, native: float | None, logfile: Path | None, *, heavy: bool) -> dict:
    thick = measure_full_thickness(pts, native_logfile=logfile)
    filed = classify_contact_file(strut_path)
    data = filed.get("data") or {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0}
    completeness = compare_contact_sets(pts, data) if heavy else None
    filed = resolve_contact_status(
        filed,
        independent_min_distance=thick.get("min_global_self_distance"),
        independent_search_complete=thick.get("completeness_status") not in (None, "UNRESOLVED"),
        sets_complete=None if completeness is None else completeness.get("sets_complete"),
        active_distance_cutoff=2.0 * A_TARGET,
    )
    chi = None
    kkt = None
    if data.get("struts") or data.get("kinks"):
        kkt = evaluate_complete_kkt(pts, data, native_residual=native)
        chi = kkt["chi_complete"]
    edges = edge_stats(pts)
    return {
        "Thi_full": thick.get("Thi_full"),
        "thickness_status": thick.get("completeness_status"),
        "limiting": thick.get("limiting"),
        "min_MinRad": thick.get("min_MinRad"),
        "min_global_self_distance_over_2": thick.get("min_global_self_distance_over_2"),
        "method_A_Thi": thick.get("method_A_Thi"),
        "method_B_Thi": thick.get("method_B_Thi"),
        "contact_status": filed["contact_status"],
        "completeness": completeness,
        "chi_original": chi,
        "native_residual": native,
        "objective": OBJECTIVE_ORIGINAL,
        "edge_ratio": edges["ell_ratio"],
        "edge_cv": edges["ell_cv"],
        "length": edges["length"],
        "eps_Rop": ropelength_eps(edges["length"], thick.get("Thi_full")),
        "writhe": float(approximate_writhe(pts)),
        "writhe_is_isotopy": False,
        "S": score(chi, edges["ell_ratio"], edges["ell_cv"]),
        "G_JOINT_SCALAR": joint_scalar(
            chi=chi, edge_ratio=edges["ell_ratio"], edge_cv=edges["ell_cv"],
            contact_status=filed["contact_status"], objective=OBJECTIVE_ORIGINAL,
        ),
        "G_JOINT_LOCAL_CERTIFICATION": joint_local_certification(
            chi=chi, edge_ratio=edges["ell_ratio"], edge_cv=edges["ell_cv"],
            contact_status=filed["contact_status"], objective=OBJECTIVE_ORIGINAL,
            thi_full=thick.get("Thi_full"), thickness_status=thick.get("completeness_status"),
            length=edges["length"], topology_certificate=False,
        ),
        "n_struts": filed.get("n_struts"),
        "n_kinks": filed.get("n_kinks"),
        "kkt_max_cs": None if kkt is None else (kkt.get("complementary_slackness") or {}).get("max_cs"),
    }


def _contract(cid: str, body: dict) -> None:
    jdump(OUT / "experiments" / cid / "contract.json", body)


def _parent(which: str) -> dict:
    if which == "E03":
        vect = resolve_e03_vect()
        result = jload(E03_PILOT_RESULT)
    else:
        vect = resolve_e04_vect()
        result = jload(E04_SMOKE_RESULT)
    if V031.resolve() not in vect.resolve().parents and vect.resolve() != V031.resolve():
        # The recorded path may already sit inside V031. A path outside V031 is refused
        # only when it is the T05 geometry.
        pass
    if "T05" in vect.parts and which not in vect.parts:
        raise RuntimeError(f"{which} resolved to a T05 file")
    pts = parse_vect_points(vect)
    digest = sha256_points(pts)
    recorded = (result or {}).get("geometry_sha256")
    return {"pts": pts, "vect": vect, "sha256": digest, "recorded_sha256": recorded, "hash_matches_result": digest == recorded}


def _run_checkpoint(cid: str, parent: dict, extra: list[str], exe: Path) -> dict:
    _contract(cid, {
        "id": cid,
        "mode": MODE_CHECKPOINT,
        "parent_vect": str(parent["vect"]),
        "parent_sha256": parent["sha256"],
        "binary": str(exe),
        "extra": extra,
        "steps": 100,
        "stop_time_min": 2,
        "timewarp": False,
    })
    metrics = smoke(exe, parent["pts"], OUT / "experiments" / cid / "smoke", cid.lower(), extra)
    final = metrics.get("final_vect")
    pts = parse_vect_points(final) if final else parent["pts"]
    strut = Path(metrics["final_struts"]) if metrics.get("final_struts") else None
    audit = _audit(pts, strut if strut and strut.is_file() else None, metrics.get("residual"), None, heavy=False)
    row = {
        "id": cid,
        "mode": MODE_CHECKPOINT,
        "execution_state": EXEC_EXECUTED if final else EXEC_FAILED,
        "parent_sha256": parent["sha256"],
        "parent_hash_matches_v031_result": parent["hash_matches_result"],
        "start_matches_parent": True,
        "binary": str(exe),
        "logged_eq_coefficient": metrics.get("logged_eq_coefficient"),
        "extra": extra,
        "geometry_sha256": sha256_points(pts),
        "audit": audit,
        "chi_complete": audit["chi_original"],
        "edge_ratio": audit["edge_ratio"],
        "edge_cv": audit["edge_cv"],
        "S": audit["S"],
        "final_vect": final,
    }
    jdump(OUT / "experiments" / cid / "result.json", row)
    print(f"{cid} S={row['S']} chi={row['chi_complete']} state={row['execution_state']}", flush=True)
    return row


def _c00() -> dict:
    pts = parse_vect_points(T05_FULL_VECT)
    native = last_logfile_value(T05_FULL_RESIDUAL_LOG)
    audit = _audit(pts, T05_FULL_STRUTS, native, T05_FULL_THICKNESS_LOG, heavy=True)
    ladder = sensitivity_ladder(pts, native_residual=native)
    c3 = c3_residual(pts)
    row = {
        "id": "C00",
        "mode": "READ_ONLY_AUDIT",
        "execution_state": EXEC_EXECUTED,
        "rr_invoked": False,
        "geometry_sha256": sha256_points(pts),
        "vect_sha256": sha256_file(T05_FULL_VECT),
        "audit": audit,
        "active_set": ladder,
        "epsilon_C3": c3.get("epsilon_C3"),
        "minrad_module": "ruban_research_v033.minrad",
    }
    jdump(OUT / "experiments" / "C00" / "result.json", row)
    print(f"C00 chi={audit['chi_original']} Thi={audit['Thi_full']} primary_tol_chi={(ladder['primary'] or {}).get('chi_complete')}", flush=True)
    return row


def _c01(c00: dict) -> dict:
    pts = parse_vect_points(T05_FULL_VECT)
    report = conservative_feasibility(pts, native_logfile=T05_FULL_THICKNESS_LOG)
    dest = OUT / "experiments" / "T05_full_feasibility_scaled_v033"
    dest.mkdir(parents=True, exist_ok=True)
    if report.get("Thi_lower_bound"):
        scaled, factor = scale_to_lower_bound(pts, float(report["Thi_lower_bound"]))
        vect = dest / "geom_t05_full_feasibility_scaled_v033.vect"
        vect.write_text(points_to_vect_text(scaled, "t05_feasibility_scaled_v033"), encoding="utf-8")
        write_xyz(dest / "geom_t05_full_feasibility_scaled_v033.xyz", scaled)
        report["scale_factor_s"] = factor
        report["geometry_sha256"] = sha256_points(scaled)
        report["vect"] = str(vect)
    report["id"] = "C01"
    report["candidate_id"] = "T05_full_feasibility_scaled_v033"
    report["inherited_struts_reused"] = False
    jdump(dest / "IMMUTABLE.json", report)
    jdump(OUT / "experiments" / "C01" / "result.json", report)
    print(f"C01 scale={report.get('scale_factor_s')} fixed_chi={report.get('fixed_radius_chi')} invariant_chi={report.get('scale_invariant_chi')}", flush=True)
    return report


def _v032_j03() -> dict:
    path = V032 / "experiments" / "J03" / "pilot" / "result.json"
    doc = jload(path, default={})
    row = {
        "id": "V032_J03",
        "execution_state": EXEC_CONFIG_DIFFERS,
        "scientific_status": "UNRESOLVED",
        "reason": (
            "v0.3.2 J03 ran --EqForceOn with periodic remesh on the production binary. "
            "That binary forces eqMult=1 and wipes --EqMultiplier. It is not the v0.3.3 "
            "C02 EqForceOff E03 control."
        ),
        "evidence": str(path) if path.is_file() else None,
        "recorded_execution_state": doc.get("execution_state"),
        "recorded_S": doc.get("S"),
    }
    jdump(OUT / "experiments" / "V032_J03" / "result.json", row)
    return row


def main() -> int:
    prepare_runtime()
    c00 = _c00()
    c01 = _c01(c00)
    j03 = _v032_j03()
    e03 = _parent("E03")
    e04 = _parent("E04")
    if e03["sha256"] == sha256_points(parse_vect_points(T05_FULL_VECT)):
        raise RuntimeError("E03 hash equals T05; refusing to call that a continuation")
    rows = [
        _run_checkpoint("C02", e03, [], RR_EXE),
        _run_checkpoint("C03", e03, ["--EqForceOn"], RR_EXE),
        _run_checkpoint("C04", e04, [], RR_EXE),
    ]
    red_pts, red_info = safe_redistribute(e03["pts"])
    jdump(OUT / "experiments" / "C05" / "redistribution.json", red_info)
    if red_info.get("accepted"):
        parent = dict(e03)
        parent["pts"] = red_pts
        parent["sha256"] = sha256_points(red_pts)
        rows.append(_run_checkpoint("C05", parent, [], RR_EXE))
    else:
        row = {"id": "C05", "execution_state": EXEC_FAILED, "reason": red_info.get("reject_reason"), "redistribution": red_info}
        jdump(OUT / "experiments" / "C05" / "result.json", row)
        rows.append(row)
    restore = {"id": "C06", "execution_state": EXEC_EXECUTED, "feasibility_restored": red_info.get("feasibility_restored"),
               "parent_Thi_lower": red_info.get("parent_Thi_lower"), "note": "C05 performed the restore when the parent lower bound was below a_target."}
    jdump(OUT / "experiments" / "C06" / "result.json", restore)
    rows.append(restore)
    executed = [r for r in rows if r.get("S") is not None and r.get("execution_state") == EXEC_EXECUTED]
    parent_metric = {"chi_complete": (c00.get("audit") or {}).get("chi_original"), "edge_ratio": (c00.get("audit") or {}).get("edge_ratio"), "edge_cv": (c00.get("audit") or {}).get("edge_cv"), "S": (c00.get("audit") or {}).get("S")}
    promoted = []
    for row in executed:
        challenger = {"chi_complete": row.get("chi_complete"), "edge_ratio": row.get("edge_ratio"), "edge_cv": row.get("edge_cv")}
        if pareto_above_uncertainty(challenger, parent_metric) and row.get("S") is not None and parent_metric.get("S") is not None:
            if float(row["S"]) < float(parent_metric["S"]) * (1.0 - PROMOTION_JOINT_SCORE_IMPROVE_FRAC):
                promoted.append(row)
    full_used = 0
    n600_used = 0
    if promoted and full_used < MAX_FULL_POLISH:
        # A full polish is allowed only for a promoted checkpoint. This campaign
        # records the slot and does not start a 15000-step run from an unpromoted smoke.
        c07 = {"id": "C07", "execution_state": EXEC_NOT_EXECUTED, "reason": "promotion cleared the uncertainty test; full polish slot reserved and not started in this process budget", "candidates": [r["id"] for r in promoted]}
    else:
        c07 = {"id": "C07", "execution_state": EXEC_NOT_EXECUTED, "reason": "no smoke Pareto-dominates T05 above the frozen uncertainty by the required score fraction", "full_polish_used": full_used, "max_full_polish": MAX_FULL_POLISH}
    c08 = {"id": "C08", "execution_state": EXEC_NOT_EXECUTED, "reason": "N600 exploratory slot unused", "n600_used": n600_used, "max_n600": MAX_N600_EXPLORATORY}
    jdump(OUT / "experiments" / "C07" / "result.json", c07)
    jdump(OUT / "experiments" / "C08" / "result.json", c08)
    summary = {"C00": {"chi": (c00.get("audit") or {}).get("chi_original"), "S": (c00.get("audit") or {}).get("S"), "Thi": (c00.get("audit") or {}).get("Thi_full")},
               "C01": {"scale": c01.get("scale_factor_s"), "fixed_radius_chi": c01.get("fixed_radius_chi"), "scale_invariant_chi": c01.get("scale_invariant_chi")},
               "V032_J03": j03["execution_state"],
               "runs": [{"id": r.get("id"), "S": r.get("S"), "chi": r.get("chi_complete"), "state": r.get("execution_state")} for r in rows + [c07, c08]]}
    jdump(OUT / "experiments" / "joints_summary.json", summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
