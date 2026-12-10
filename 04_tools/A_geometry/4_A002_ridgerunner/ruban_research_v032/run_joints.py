#!/usr/bin/env python3
"""J00 audit, J01 feasibility scale, J02–J05 checkpoint continuation."""

from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import edge_stats, parse_vect_points, total_length, write_xyz  # noqa: E402
from ruban_cert_v020.rr_runner import configure_env, run_ridgerunner  # noqa: E402
from ruban_cert_v020.topology import approximate_writhe  # noqa: E402
from ruban_research_v030.struts import parse_struts_file_fractional  # noqa: E402
from ruban_research_v031.c3_symmetry import c3_residual  # noqa: E402
from ruban_research_v031.complete_kkt import evaluate_complete_kkt  # noqa: E402
from ruban_research_v031.evidence import file_sha, jdump, jload, sha256_points  # noqa: E402
from ruban_research_v032.constants import (  # noqa: E402
    A_TARGET,
    BUDGET_FULL_MIN,
    BUDGET_FULL_STEPS,
    BUDGET_PILOT_MIN,
    BUDGET_PILOT_STEPS,
    BUDGET_SMOKE_MIN,
    BUDGET_SMOKE_STEPS,
    CONTACT_DETECTED,
    EXEC_EXECUTED,
    EXEC_FAILED,
    EXEC_NOT,
    MODE_CHECKPOINT,
    MODE_RESTART,
    OBJECTIVE_ORIGINAL,
    REDIST_PILOT_INTERVAL,
    REDIST_SMOKE_INTERVAL,
)
from ruban_research_v032.contact_status import classify_contact_file, resolve_contact_status  # noqa: E402
from ruban_research_v032.feasibility import redetect_and_audit, scale_to_thickness  # noqa: E402
from ruban_research_v032.full_thickness import measure_full_thickness  # noqa: E402
from ruban_research_v032.joint_gates import joint_local_certification, joint_scalar, ropelength_eps  # noqa: E402
from ruban_research_v032.paths import (  # noqa: E402
    E03_PILOT_RESULT,
    E04_SMOKE_RESULT,
    OUT,
    RR_EXE,
    T05_FULL_STRUTS,
    T05_FULL_THICKNESS_LOG,
    T05_FULL_VECT,
    V030,
    V031,
)
from ruban_research_v032.ranking import score_v032  # noqa: E402
from ruban_research_v032.redistribution import safe_redistribute  # noqa: E402

PRIMARY = (
    {"id": "J02", "parent_key": "E03_pilot", "eq_force": True, "remesh": "none"},
    {"id": "J03", "parent_key": "E03_pilot", "eq_force": True, "remesh": "periodic"},
    {"id": "J04", "parent_key": "E04_smoke", "eq_force": False, "remesh": "periodic"},
    {"id": "J05", "parent_key": "E04_smoke", "eq_force": True, "remesh": "once"},
)


def _parents() -> dict[str, dict]:
    out = {}
    for key, path in (("E03_pilot", E03_PILOT_RESULT), ("E04_smoke", E04_SMOKE_RESULT)):
        doc = jload(path)
        vect = Path(doc["rr"]["final_vect"])
        if V030.resolve() in vect.resolve().parents or vect.resolve().is_relative_to(V030.resolve()):
            raise RuntimeError(f"{key} resolved inside v0.3.0; refusing to treat it as an E0 checkpoint")
        if "T05" in vect.parts and "E03" not in vect.parts and "E04" not in vect.parts:
            raise RuntimeError(f"{key} points at T05, not an E03/E04 checkpoint")
        pts = parse_vect_points(vect)
        digest = sha256_points(pts)
        if digest != doc["geometry_sha256"]:
            raise RuntimeError(f"{key} VECT hash {digest} != result.json {doc['geometry_sha256']}")
        out[key] = {"pts": pts, "vect": vect, "sha256": digest, "result": doc}
    return out


def _audit_geometry(pts: np.ndarray, strut_path: Path | None, native: float | None, logfile: Path | None) -> dict:
    thick = measure_full_thickness(pts, native_logfile=logfile)
    filed = classify_contact_file(strut_path)
    filed = resolve_contact_status(
        filed,
        independent_min_distance=thick.get("min_global_self_distance"),
        independent_search_complete=thick.get("completeness_status") not in (None, "UNRESOLVED"),
        active_distance_cutoff=2.0 * A_TARGET,
    )
    data = filed.get("data") or {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0}
    if filed["contact_status"] == CONTACT_DETECTED and data.get("struts") is not None:
        kkt = evaluate_complete_kkt(pts, data, native_residual=native)
        chi = kkt["chi_complete"]
    else:
        kkt = None
        chi = None
    edges = edge_stats(pts)
    scalar = joint_scalar(
        chi=chi, edge_ratio=edges["ell_ratio"], edge_cv=edges["ell_cv"],
        contact_status=filed["contact_status"], objective=OBJECTIVE_ORIGINAL,
    )
    local = joint_local_certification(
        chi=chi, edge_ratio=edges["ell_ratio"], edge_cv=edges["ell_cv"],
        contact_status=filed["contact_status"], objective=OBJECTIVE_ORIGINAL,
        thi_full=thick.get("Thi_full"), thickness_status=thick.get("completeness_status"),
        length=edges["length"], topology_certificate=False,
        topology_note="Writhe is a chirality proxy, not an isotopy certificate.",
    )
    return {
        "Thi_full": thick.get("Thi_full"),
        "thickness_status": thick.get("completeness_status"),
        "limiting": thick.get("limiting"),
        "min_MinRad": thick.get("min_MinRad"),
        "min_global_self_distance_over_2": thick.get("min_global_self_distance_over_2"),
        "contact_status": filed["contact_status"],
        "chi_original": chi,
        "native_residual": native,
        "objective": OBJECTIVE_ORIGINAL,
        "edge_ratio": edges["ell_ratio"],
        "edge_cv": edges["ell_cv"],
        "length": edges["length"],
        "eps_Rop": ropelength_eps(edges["length"], thick.get("Thi_full")),
        "writhe": float(approximate_writhe(pts)),
        "S": score_v032(chi, edges["ell_ratio"], edges["ell_cv"]),
        "G_JOINT_SCALAR": scalar,
        "G_JOINT_LOCAL_CERTIFICATION": local,
        "kkt_shape": None if kkt is None else kkt.get("rigidity_matrix_shape_complete"),
        "n_struts": filed.get("n_struts"),
        "n_kinks": filed.get("n_kinks"),
    }


def _run_rr(exe: Path, pts: np.ndarray, work: Path, tag: str, steps: int, minutes: int, eq_force: bool) -> dict:
    minutes = int(minutes)
    if minutes < 1:
        raise ValueError("StopTime must be a positive integer number of minutes")
    args = ["--EqOn", "-s", str(int(steps)), f"--StopTime={minutes}"]
    if eq_force:
        args.append("--EqForceOn")
    if any(flag.lower().startswith("--timewarp") for flag in args):
        raise RuntimeError("Timewarp must stay off")
    work.mkdir(parents=True, exist_ok=True)
    with (work / "commands.txt").open("a", encoding="utf-8") as handle:
        return run_ridgerunner(
            pts, workdir=work, tag=tag, exe=exe, args=args, tube_radius=A_TARGET, threads=8,
            autoscale=False, log_fh=handle,
        )


def _execute_job(exe: Path, spec: dict, stage: str, parent_pts: np.ndarray, parent_meta: dict) -> dict:
    root = OUT / "experiments" / spec["id"] / stage
    cached = root / "result.json"
    if cached.is_file() and "--force" not in sys.argv:
        return jload(cached)
    steps = {"smoke": BUDGET_SMOKE_STEPS, "pilot": BUDGET_PILOT_STEPS, "full": BUDGET_FULL_STEPS}[stage]
    minutes = {"smoke": BUDGET_SMOKE_MIN, "pilot": BUDGET_PILOT_MIN, "full": BUDGET_FULL_MIN}[stage]
    interval = REDIST_SMOKE_INTERVAL if stage == "smoke" else REDIST_PILOT_INTERVAL
    t0 = time.perf_counter()
    pts = parent_pts.copy()
    redist = []
    metrics = None
    fatal = None
    if spec["remesh"] == "once":
        pts, info = safe_redistribute(pts, "once")
        redist.append(info)
        if not info["accepted"]:
            fatal = "initial redistribution rejected"
    if fatal is None and spec["remesh"] == "periodic":
        remaining = steps
        cycle = 0
        while remaining > 0 and (time.perf_counter() - t0) < minutes * 60.0:
            chunk = min(interval, remaining)
            left = max(1, int(minutes - (time.perf_counter() - t0) / 60.0))
            cycle += 1
            metrics = _run_rr(exe, pts, root / f"cycle_{cycle:02d}", f"{spec['id'].lower()}_{stage}_{cycle}", chunk, left, spec["eq_force"])
            remaining -= chunk
            if not metrics.get("final_vect"):
                fatal = metrics.get("error") or "missing final.vect"
                break
            pts = parse_vect_points(metrics["final_vect"])
            if remaining <= 0 or (time.perf_counter() - t0) >= minutes * 60.0:
                break
            pts_new, info = safe_redistribute(pts, "once")
            info["cycle"] = cycle
            redist.append(info)
            if not info["accepted"]:
                fatal = "redistribution rejected; last solver geometry retained"
                break
            pts = pts_new
    elif fatal is None:
        metrics = _run_rr(exe, pts, root / "rr", f"{spec['id'].lower()}_{stage}", steps, minutes, spec["eq_force"])
        if not metrics.get("final_vect"):
            fatal = metrics.get("error") or "missing final.vect"
        else:
            pts = parse_vect_points(metrics["final_vect"])
    logfile = None
    strut_path = None
    native = None
    if metrics and metrics.get("final_vect"):
        final = Path(metrics["final_vect"])
        logfile = final.parent / "logfiles" / "thickness.dat"
        if metrics.get("final_struts"):
            strut_path = Path(metrics["final_struts"])
        native = metrics.get("residual")
    audit = _audit_geometry(pts, strut_path, native, logfile if logfile and logfile.is_file() else None)
    start_hash = sha256_points(parent_pts)
    row = {
        "id": spec["id"],
        "stage": stage,
        "mode": MODE_CHECKPOINT,
        "parent_key": spec["parent_key"],
        "parent_vect": str(parent_meta["vect"]),
        "parent_geometry_sha256": parent_meta["sha256"],
        "start_geometry_sha256": start_hash,
        "start_matches_parent": start_hash == parent_meta["sha256"],
        "eq_force": spec["eq_force"],
        "remesh": spec["remesh"],
        "flags": {"Timewarp": False, "EqOn": True, "EqForceOn": spec["eq_force"], "StopResidual": None, "StopTime_unit": "integer_minutes"},
        "redistributions": redist,
        "rr": None if metrics is None else {
            "returncode": metrics.get("returncode"),
            "stop_reason": metrics.get("stop_reason"),
            "residual_native": metrics.get("residual"),
            "thickness_native": metrics.get("thickness"),
            "final_vect": metrics.get("final_vect"),
            "final_struts": metrics.get("final_struts"),
            "cmd": metrics.get("cmd"),
        },
        "execution_state": EXEC_FAILED if fatal and metrics is None else EXEC_EXECUTED,
        "reason": fatal,
        "geometry_sha256": sha256_points(pts),
        "audit": audit,
        "chi_original": audit["chi_original"],
        "edge_ratio": audit["edge_ratio"],
        "edge_cv": audit["edge_cv"],
        "S": audit["S"],
        "elapsed_s": time.perf_counter() - t0,
    }
    ck = OUT / "checkpoints" / spec["id"] / stage
    ck.mkdir(parents=True, exist_ok=True)
    write_xyz(ck / "final.xyz", pts)
    if metrics and metrics.get("final_vect"):
        shutil.copy2(metrics["final_vect"], ck / "final.vect")
    if strut_path and strut_path.is_file():
        shutil.copy2(strut_path, ck / "final.struts")
    row["checkpoint"] = str(ck)
    jdump(cached, row)
    print(f"{spec['id']} {stage} S={row['S']} chi={row['chi_original']} state={row['execution_state']}", flush=True)
    return row


def _j00() -> dict:
    path = OUT / "experiments" / "J00" / "result.json"
    if path.is_file() and "--force" not in sys.argv:
        return jload(path)
    pts = parse_vect_points(T05_FULL_VECT)
    native = None
    residual_log = T05_FULL_VECT.parent / "logfiles" / "residual.dat"
    from ruban_research_v031.evidence import last_logfile_value
    native = last_logfile_value(residual_log)
    audit = _audit_geometry(pts, T05_FULL_STRUTS, native, T05_FULL_THICKNESS_LOG)
    c3 = c3_residual(pts)
    row = {
        "id": "J00",
        "mode": "READ_ONLY_AUDIT",
        "execution_state": EXEC_EXECUTED,
        "parent": "T05_full",
        "geometry_sha256": sha256_points(pts),
        "vect_sha256": file_sha(T05_FULL_VECT),
        "audit": audit,
        "epsilon_C3": c3.get("epsilon_C3"),
        "c3_threshold_is_canon": False,
        "rr_invoked": False,
    }
    jdump(path, row)
    return row


def _j01(j00: dict) -> dict:
    dest = OUT / "experiments" / "T05_full_feasibility_scaled"
    marker = dest / "IMMUTABLE.json"
    if marker.is_file() and "--force" not in sys.argv:
        return jload(marker)
    thi = (j00.get("audit") or {}).get("Thi_full")
    if thi is None:
        row = {"id": "J01", "execution_state": EXEC_NOT, "reason": "T05 full thickness is unresolved"}
        jdump(OUT / "experiments" / "J01" / "result.json", row)
        return row
    pts = parse_vect_points(T05_FULL_VECT)
    scaled, factor = scale_to_thickness(pts, float(thi))
    audit = redetect_and_audit(scaled)
    dest.mkdir(parents=True, exist_ok=True)
    from ruban_cert_v020.geometry import points_to_vect_text
    vect = dest / "geom_t05_full_feasibility_scaled.vect"
    vect.write_text(points_to_vect_text(scaled, "t05_full_feasibility_scaled"), encoding="utf-8")
    write_xyz(dest / "geom_t05_full_feasibility_scaled.xyz", scaled)
    row = {
        "id": "J01",
        "candidate_id": "T05_full_feasibility_scaled",
        "immutable": True,
        "execution_state": EXEC_EXECUTED,
        "parent": "T05_full",
        "scale_factor_s": factor,
        "s_definition": "a_target / Thi_full",
        "Thi_full_before": thi,
        "geometry_sha256": sha256_points(scaled),
        "inherited_struts_reused": False,
        "audit": audit,
        "S": score_v032(audit.get("chi_original"), audit.get("edge_ratio"), audit.get("edge_cv")),
    }
    jdump(marker, row)
    jdump(OUT / "experiments" / "J01" / "result.json", row)
    print(f"J01 scale={factor:.12g} Thi_after={audit.get('Thi_full')}", flush=True)
    return row


def _select(rows: list[dict], limit: int) -> list[dict]:
    done = [r for r in rows if r.get("execution_state") == EXEC_EXECUTED and r.get("S") is not None]
    done.sort(key=lambda r: float(r["S"]))
    return done[:limit]


def main() -> int:
    if not RR_EXE.is_file():
        raise SystemExit(f"ridgerunner missing: {RR_EXE}")
    exe = configure_env(8)
    j00 = _j00()
    j01 = _j01(j00)
    parents = _parents()
    smokes = []
    for spec in PRIMARY:
        if spec["parent_key"] not in ("E03_pilot", "E04_smoke"):
            raise RuntimeError("primary jobs must continue from E03 or E04")
        meta = parents[spec["parent_key"]]
        if sha256_points(meta["pts"]) == sha256_points(parse_vect_points(T05_FULL_VECT)):
            raise RuntimeError(f"{spec['id']} parent hash equals T05 full; this is a restart, not a continuation")
        smokes.append(_execute_job(exe, spec, "smoke", meta["pts"], meta))
    pilots = []
    for smoke in _select(smokes, 2):
        spec = dict(next(s for s in PRIMARY if s["id"] == smoke["id"]))
        parent_pts = parse_vect_points(Path(smoke["rr"]["final_vect"])) if smoke.get("rr") and smoke["rr"].get("final_vect") else None
        if parent_pts is None:
            continue
        meta = {
            "pts": parent_pts,
            "vect": Path(smoke["rr"]["final_vect"]),
            "sha256": sha256_points(parent_pts),
        }
        spec["parent_key"] = f"{smoke['id']}_smoke"
        pilots.append(_execute_job(exe, spec, "pilot", parent_pts, meta))
    fulls = []
    eligible = [p for p in pilots if (p.get("audit") or {}).get("G_JOINT_SCALAR", {}).get("scientific_status") == "PASS"]
    if not eligible:
        full_row = {"execution_state": EXEC_NOT, "reason": "no pilot passed G_JOINT_SCALAR, so full polish is not eligible", "n_full": 0}
    else:
        for pilot in eligible[:2]:
            spec = dict(next(s for s in PRIMARY if s["id"] == pilot["id"]))
            pts = parse_vect_points(Path(pilot["rr"]["final_vect"]))
            meta = {"pts": pts, "vect": Path(pilot["rr"]["final_vect"]), "sha256": sha256_points(pts)}
            spec["parent_key"] = f"{pilot['id']}_pilot"
            fulls.append(_execute_job(exe, spec, "full", pts, meta))
        full_row = {"execution_state": EXEC_EXECUTED, "n_full": len(fulls)}
    local_pass = any(
        (row.get("audit") or {}).get("G_JOINT_LOCAL_CERTIFICATION", {}).get("scientific_status") == "PASS"
        for row in [j00, *smokes, *pilots, *fulls]
        if isinstance(row, dict) and row.get("audit")
    )
    if not local_pass:
        phase_f = {
            "execution_state": EXEC_NOT,
            "scientific_status": "BLOCKED",
            "reason": "Resolution and multistart stay blocked: no candidate passed G_JOINT_LOCAL_CERTIFICATION.",
        }
    else:
        phase_f = {
            "execution_state": EXEC_NOT,
            "scientific_status": "UNRESOLVED",
            "reason": "A local certificate passed, but the N600/N1200 ladder was not started in this process.",
        }
    jdump(OUT / "experiments" / "phase_f.json", phase_f)
    summary = {
        "J00": {"chi_original": (j00.get("audit") or {}).get("chi_original"), "Thi_full": (j00.get("audit") or {}).get("Thi_full"), "contact_status": (j00.get("audit") or {}).get("contact_status"), "S": (j00.get("audit") or {}).get("S"), "epsilon_C3": j00.get("epsilon_C3")},
        "J01": {"scale_factor_s": j01.get("scale_factor_s"), "Thi_full": (j01.get("audit") or {}).get("Thi_full"), "chi_original": (j01.get("audit") or {}).get("chi_original"), "S": j01.get("S"), "contact_status": (j01.get("audit") or {}).get("contact_status")},
        "smokes": [{"id": r["id"], "S": r.get("S"), "chi_original": r.get("chi_original"), "edge_ratio": r.get("edge_ratio"), "edge_cv": r.get("edge_cv"), "execution_state": r.get("execution_state"), "mode": r.get("mode"), "parent_geometry_sha256": r.get("parent_geometry_sha256")} for r in smokes],
        "pilots": [{"id": r["id"], "S": r.get("S"), "chi_original": r.get("chi_original"), "edge_ratio": r.get("edge_ratio"), "execution_state": r.get("execution_state")} for r in pilots],
        "full_polish": full_row,
        "phase_f": phase_f,
        "restart_mode_used_for_primary": False,
        "primary_mode": MODE_CHECKPOINT,
    }
    jdump(OUT / "experiments" / "joints_summary.json", summary)
    print("joints summary written", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
