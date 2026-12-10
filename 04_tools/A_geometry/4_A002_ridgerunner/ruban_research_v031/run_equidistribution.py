#!/usr/bin/env python3
"""E00–E06 equidistribution. Smoke first, then at most two pilots.

Parent is v0.3.0 T05 full. Complete KKT is recomputed on solver outputs.
Full polish and E07/E08 stay unexecuted until a joint-feasible strategy exists.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import edge_stats, parse_vect_points, write_xyz  # noqa: E402
from ruban_cert_v020.normal_residual import unit_tangents  # noqa: E402
from ruban_cert_v020.rr_runner import configure_env, run_ridgerunner  # noqa: E402
from ruban_cert_v020.topology import approximate_writhe  # noqa: E402
from ruban_research_v030.remesh import equidistribute, remesh_report  # noqa: E402
from ruban_research_v030.struts import parse_struts_file_fractional  # noqa: E402
from ruban_research_v031.complete_kkt import evaluate_complete_kkt  # noqa: E402
from ruban_research_v031.constants import (  # noqa: E402
    A_TARGET,
    BUDGET_PILOT_MIN,
    BUDGET_PILOT_STEPS,
    BUDGET_SMOKE_MIN,
    BUDGET_SMOKE_STEPS,
    EXEC_EXECUTED,
    EXEC_FAILED,
    EXEC_NOT,
    GATE_BLOCKED,
    REDIST_MAX_MEAN_DISP_OVER_MEAN_EDGE,
    REDIST_PILOT_INTERVAL,
    REDIST_SMOKE_INTERVAL,
    THICKNESS_UNRECOVERABLE_BELOW,
)
from ruban_research_v031.evidence import (  # noqa: E402
    eq_score,
    file_sha,
    independent_thickness,
    jdump,
    jload,
    sha256_points,
)
from ruban_research_v031.minrad import detect_active_minrad  # noqa: E402
from ruban_research_v031.paths import OUT, T05_FULL_STRUTS, T05_FULL_VECT  # noqa: E402

EXPERIMENTS = (
    {"id": "E00", "eq_force": False, "remesh": "audit", "needs_eq_force": False},
    {"id": "E01", "eq_force": True, "remesh": "none", "needs_eq_force": True},
    {"id": "E02", "eq_force": False, "remesh": "once", "needs_eq_force": False},
    {"id": "E03", "eq_force": True, "remesh": "once", "needs_eq_force": True},
    {"id": "E04", "eq_force": False, "remesh": "periodic", "needs_eq_force": False},
    {"id": "E05", "eq_force": True, "remesh": "periodic", "needs_eq_force": True},
    {"id": "E06", "eq_force": False, "remesh": "tangential", "needs_eq_force": False},
)


def _help_has(exe: Path, flag: str) -> bool:
    text = subprocess.check_output([str(exe), "--help"], text=True, stderr=subprocess.STDOUT)
    return flag in text


def _tangential(pts: np.ndarray) -> tuple[np.ndarray, dict]:
    target = equidistribute(pts, len(pts))
    disp = target - pts
    tangents = unit_tangents(pts)
    move = np.sum(disp * tangents, axis=1, keepdims=True) * tangents
    out = pts + move
    mean_edge = float(edge_stats(pts)["ell_mean"])
    mean_move = float(np.mean(np.linalg.norm(move, axis=1)))
    return out, {
        "kind": "tangential_component_of_equidistribution",
        "mean_move": mean_move,
        "mean_edge": mean_edge,
        "move_over_mean_edge": mean_move / mean_edge if mean_edge else None,
        "length_before": float(edge_stats(pts)["length"]),
        "length_after": float(edge_stats(out)["length"]),
        "note": "Tangential projection can change polygonal thickness and length.",
    }


def _redistribute(pts: np.ndarray, kind: str) -> tuple[np.ndarray, dict]:
    if kind == "tangential":
        out, info = _tangential(pts)
    else:
        out = equidistribute(pts, len(pts))
        info = remesh_report(pts, out)
        mean_edge = float(edge_stats(pts)["ell_mean"])
        mean_move = float(info["mean_vertex_distance_best_shift"])
        info["move_over_mean_edge"] = mean_move / mean_edge if mean_edge else None
        info["kind"] = "arclength_equidistribution"
    ratio = info.get("move_over_mean_edge")
    info["accepted"] = bool(ratio is not None and ratio <= REDIST_MAX_MEAN_DISP_OVER_MEAN_EDGE)
    info["reject_threshold"] = REDIST_MAX_MEAN_DISP_OVER_MEAN_EDGE
    return out, info


def _kkt(pts: np.ndarray, struts: Path | None, native: float | None) -> dict:
    data = (
        parse_struts_file_fractional(struts)
        if struts and Path(struts).is_file()
        else {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0}
    )
    t0 = time.perf_counter()
    rep = evaluate_complete_kkt(pts, data, native_residual=native)
    proxy = independent_thickness(pts, data)
    detected = detect_active_minrad(pts)
    return {
        "chi_complete": rep["chi_complete"],
        "chi_strut_only": rep["chi_strut_only"],
        "abs_diff_vs_native": rep["abs_diff_complete_vs_native"],
        "n_kinks_modelled": rep["n_kinks_modelled"],
        "n_struts": rep["n_struts"],
        "shape": rep["rigidity_matrix_shape_complete"],
        "dual_feasibility_fitted": rep["dual_feasibility_fitted"],
        "independent_minrad_vertices": [d["vertex"] for d in detected],
        "Thi_p_proxy": proxy["Thi_p_proxy"],
        "elapsed_s": time.perf_counter() - t0,
        "contact_file_used": struts is not None and Path(struts).is_file(),
    }


def _audit_parent() -> dict:
    pts = parse_vect_points(T05_FULL_VECT)
    phase_a = jload(OUT / "audit" / "independent_complete_kkt.json", {})
    cached = phase_a.get("T05_full") if isinstance(phase_a, dict) else None
    if cached and cached.get("chi_complete") is not None:
        kkt = {
            "chi_complete": cached["chi_complete"],
            "chi_strut_only": cached["chi_strut_only"],
            "abs_diff_vs_native": cached["abs_diff_vs_native"],
            "n_kinks_modelled": cached["n_kinks_modelled"],
            "shape": cached["shape"],
            "origin": "phase_a",
        }
    else:
        kkt = _kkt(pts, T05_FULL_STRUTS, None)
        kkt["origin"] = "recomputed"
    edges = edge_stats(pts)
    writhe = float(approximate_writhe(pts))
    return {
        "id": "E00",
        "execution_state": EXEC_EXECUTED,
        "scientific_role": "read-only audit of parent T05 full",
        "parent": "T05_full",
        "N": len(pts),
        "geometry_sha256": sha256_points(pts),
        "vect_sha256": file_sha(T05_FULL_VECT),
        "struts_sha256": file_sha(T05_FULL_STRUTS),
        "edge_ratio": edges["ell_ratio"],
        "edge_cv": edges["ell_cv"],
        "J_eq": edges["ell_cv"] ** 2,
        "length": edges["length"],
        "writhe": writhe,
        "kkt": kkt,
        "joint_score": eq_score(kkt.get("chi_complete"), edges["ell_ratio"], edges["ell_cv"]),
        "rr_invoked": False,
    }


def _run_rr(exe: Path, pts: np.ndarray, work: Path, tag: str, steps: int, minutes: float, eq_force: bool) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    # Installed argtable accepts an integer number of minutes, not a decimal.
    stop_minutes = max(1, int(round(float(minutes))))
    args = ["--EqOn", "-s", str(int(steps)), f"--StopTime={stop_minutes}"]
    if eq_force:
        args.append("--EqForceOn")
    with (work / "commands.txt").open("a", encoding="utf-8") as fh:
        metrics = run_ridgerunner(
            pts,
            workdir=work,
            tag=tag,
            exe=exe,
            args=args,
            tube_radius=A_TARGET,
            threads=8,
            autoscale=False,
            log_fh=fh,
        )
    return metrics


def _run_strategy(exe: Path, spec: dict, stage: str, parent_pts: np.ndarray, parent_writhe: float) -> dict:
    steps_budget = BUDGET_SMOKE_STEPS if stage == "smoke" else BUDGET_PILOT_STEPS
    minutes_budget = BUDGET_SMOKE_MIN if stage == "smoke" else BUDGET_PILOT_MIN
    interval = REDIST_SMOKE_INTERVAL if stage == "smoke" else REDIST_PILOT_INTERVAL
    root = OUT / "experiments" / spec["id"] / stage
    if root.joinpath("result.json").is_file() and "--force" not in sys.argv:
        return jload(root / "result.json")
    t0 = time.perf_counter()
    redist_log = []
    pts = parent_pts.copy()
    kind = spec["remesh"]
    if kind in ("once", "tangential"):
        pts_new, info = _redistribute(pts, "tangential" if kind == "tangential" else "once")
        redist_log.append(info)
        if not info["accepted"]:
            row = {
                "id": spec["id"],
                "stage": stage,
                "execution_state": EXEC_FAILED,
                "reason": "redistribution displacement exceeded the frozen threshold",
                "redistributions": redist_log,
                "eligible_for_pilot": False,
            }
            jdump(root / "result.json", row)
            return row
        pts = pts_new
    metrics = None
    fatal = None
    if kind == "periodic":
        remaining = steps_budget
        cycle = 0
        while remaining > 0 and (time.perf_counter() - t0) < minutes_budget * 60.0:
            chunk = min(interval, remaining)
            left_min = minutes_budget - (time.perf_counter() - t0) / 60.0
            cycle += 1
            metrics = _run_rr(
                exe, pts, root / f"cycle_{cycle:02d}", f"{spec['id'].lower()}_{stage}_{cycle}", chunk, left_min, spec["eq_force"]
            )
            remaining -= chunk
            if not metrics.get("final_vect"):
                fatal = metrics.get("error") or "missing final.vect"
                break
            pts = parse_vect_points(metrics["final_vect"])
            if remaining <= 0 or (time.perf_counter() - t0) >= minutes_budget * 60.0:
                break
            pts_new, info = _redistribute(pts, "once")
            info["cycle"] = cycle
            redist_log.append(info)
            if not info["accepted"]:
                fatal = "redistribution rejected; last solver geometry retained"
                break
            pts = pts_new
    else:
        metrics = _run_rr(
            exe, pts, root / "rr", f"{spec['id'].lower()}_{stage}", steps_budget, minutes_budget, spec["eq_force"]
        )
        if not metrics.get("final_vect"):
            fatal = metrics.get("error") or "missing final.vect"
        else:
            pts = parse_vect_points(metrics["final_vect"])
    row = {
        "id": spec["id"],
        "stage": stage,
        "parent": "T05_full",
        "eq_force": spec["eq_force"],
        "remesh": kind,
        "flags": {
            "Timewarp": False,
            "EqOn": True,
            "EqForceOn": spec["eq_force"],
            "StopResidual": None,
            "note": "EqOn is the installed ratio>3 trigger. EqForceOn is the experimental factor. StopResidual is omitted.",
        },
        "redistributions": redist_log,
        "elapsed_s": time.perf_counter() - t0,
        "rr": {
            "returncode": None if metrics is None else metrics.get("returncode"),
            "stop_reason": None if metrics is None else metrics.get("stop_reason"),
            "residual_native": None if metrics is None else metrics.get("residual"),
            "thickness_native": None if metrics is None else metrics.get("thickness"),
            "ropelength_native": None if metrics is None else metrics.get("ropelength_rr"),
            "rcond": None if metrics is None else metrics.get("rcond"),
            "final_vect": None if metrics is None else metrics.get("final_vect"),
            "final_struts": None if metrics is None else metrics.get("final_struts"),
            "cmd": None if metrics is None else metrics.get("cmd"),
        },
    }
    if fatal and (metrics is None or not metrics.get("final_vect")):
        row["execution_state"] = EXEC_FAILED
        row["reason"] = fatal
        row["eligible_for_pilot"] = False
        jdump(root / "result.json", row)
        return row
    edges = edge_stats(pts)
    writhe = float(approximate_writhe(pts))
    sign_flip = (writhe >= 0) != (parent_writhe >= 0)
    struts = None
    if metrics and metrics.get("final_struts") and Path(metrics["final_struts"]).is_file():
        struts = Path(metrics["final_struts"])
    print(f"complete KKT {spec['id']} {stage}", flush=True)
    kkt = _kkt(pts, struts, None if metrics is None else metrics.get("residual"))
    thi = row["rr"]["thickness_native"]
    if thi is None:
        thi = kkt["Thi_p_proxy"]
    unrecoverable = thi is not None and float(thi) < THICKNESS_UNRECOVERABLE_BELOW
    score = eq_score(kkt["chi_complete"], edges["ell_ratio"], edges["ell_cv"])
    ck = OUT / "checkpoints" / spec["id"] / stage
    ck.mkdir(parents=True, exist_ok=True)
    write_xyz(ck / "final.xyz", pts)
    if metrics and metrics.get("final_vect"):
        shutil.copy2(metrics["final_vect"], ck / "final.vect")
    if struts:
        shutil.copy2(struts, ck / "final.struts")
    row.update(
        {
            "execution_state": EXEC_EXECUTED,
            "reason": fatal,
            "N": len(pts),
            "geometry_sha256": sha256_points(pts),
            "edge_ratio": edges["ell_ratio"],
            "edge_cv": edges["ell_cv"],
            "J_eq": edges["ell_cv"] ** 2,
            "length": edges["length"],
            "writhe": writhe,
            "writhe_sign_flipped": bool(sign_flip),
            "thickness_used": thi,
            "thickness_unrecoverable": bool(unrecoverable),
            "kkt": kkt,
            "joint_score": score,
            "eligible_for_pilot": bool(
                score is not None and not sign_flip and not unrecoverable and fatal is None
            ),
            "checkpoint": str(ck),
        }
    )
    jdump(root / "result.json", row)
    return row


def main() -> int:
    exe = configure_env(8)
    has_eq = _help_has(exe, "--EqForceOn")
    has_tw = _help_has(exe, "--Timewarp")
    parent = parse_vect_points(T05_FULL_VECT)
    e00 = _audit_parent()
    jdump(OUT / "experiments" / "E00" / "audit" / "result.json", e00)
    parent_writhe = float(e00["writhe"])
    smoke_rows = []
    for spec in EXPERIMENTS:
        if spec["id"] == "E00":
            continue
        if spec["needs_eq_force"] and not has_eq:
            row = {
                "id": spec["id"],
                "stage": "smoke",
                "execution_state": EXEC_NOT,
                "scientific_status": GATE_BLOCKED,
                "reason": "--EqForceOn is not in the installed ridgerunner help text",
                "eligible_for_pilot": False,
            }
            jdump(OUT / "experiments" / spec["id"] / "smoke" / "result.json", row)
            smoke_rows.append(row)
            continue
        print(f"smoke {spec['id']}", flush=True)
        smoke_rows.append(_run_strategy(exe, spec, "smoke", parent, parent_writhe))
    eligible = [r for r in smoke_rows if r.get("eligible_for_pilot")]
    eligible.sort(key=lambda r: r.get("joint_score") if r.get("joint_score") is not None else 1e9)
    chosen = eligible[:2]
    pilots = []
    if "--smoke-only" not in sys.argv:
        for row in chosen:
            spec = next(s for s in EXPERIMENTS if s["id"] == row["id"])
            print(f"pilot {spec['id']}", flush=True)
            pilots.append(_run_strategy(exe, spec, "pilot", parent, parent_writhe))
    summary = {
        "parent": "T05_full",
        "parent_vect": str(T05_FULL_VECT),
        "installed_flags": {"EqForceOn": has_eq, "Timewarp": has_tw, "EqOn": True},
        "stop_rules": {
            "omit_StopResidual": True,
            "fatal_solver": True,
            "writhe_sign_flip_ineligible": True,
            "thickness_unrecoverable_below": THICKNESS_UNRECOVERABLE_BELOW,
            "redistribution_mean_move_over_mean_edge_max": REDIST_MAX_MEAN_DISP_OVER_MEAN_EDGE,
            "budgets": {
                "smoke_steps": BUDGET_SMOKE_STEPS,
                "smoke_minutes": BUDGET_SMOKE_MIN,
                "pilot_steps": BUDGET_PILOT_STEPS,
                "pilot_minutes": BUDGET_PILOT_MIN,
            },
        },
        "E00": e00,
        "smoke": smoke_rows,
        "pilot_selected_from_smoke": [r["id"] for r in chosen],
        "pilots": pilots,
        "full_polish": {"execution_state": EXEC_NOT, "reason": "At most two pilots; full polish not selected in this run."},
        "E07_E08": {
            "execution_state": EXEC_NOT,
            "reason": "Started only after a strategy meets the joint local gates. Not started from smoke rank alone.",
        },
    }
    jdump(OUT / "experiments" / "equidistribution_experiments.json", summary)
    jdump(
        OUT / "experiments" / "redistribution_validation.json",
        {"runs": [{"id": r.get("id"), "stage": r.get("stage"), "redistributions": r.get("redistributions")} for r in smoke_rows + pilots]},
    )
    jdump(
        OUT / "experiments" / "checkpoint_registry.json",
        {
            "checkpoints": [
                {"id": r.get("id"), "stage": r.get("stage"), "path": r.get("checkpoint"), "geometry_sha256": r.get("geometry_sha256")}
                for r in smoke_rows + pilots
                if r.get("checkpoint")
            ]
        },
    )
    jdump(
        OUT / "experiments" / "edge_distribution_report.json",
        {
            "parent_E00": {"edge_ratio": e00["edge_ratio"], "edge_cv": e00["edge_cv"], "J_eq": e00["J_eq"]},
            "runs": [
                {
                    "id": r.get("id"),
                    "stage": r.get("stage"),
                    "edge_ratio": r.get("edge_ratio"),
                    "edge_cv": r.get("edge_cv"),
                    "J_eq": r.get("J_eq"),
                    "chi_complete": (r.get("kkt") or {}).get("chi_complete"),
                }
                for r in smoke_rows + pilots
            ],
        },
    )
    print("pilot selection", [r["id"] for r in chosen], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
