#!/usr/bin/env python3
"""Phase B — failure isolation + controlled solver recovery matrix."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import (  # noqa: E402
    edge_stats,
    load_xyz,
    parse_vect_points,
    ruban_trefoil,
    write_xyz,
)
from ruban_cert_v020.rr_runner import configure_env, run_ridgerunner  # noqa: E402
from ruban_research_v030.constants import (  # noqa: E402
    A_TARGET,
    BUDGET_FULL_MIN,
    BUDGET_FULL_STEPS,
    BUDGET_PILOT_MIN,
    BUDGET_PILOT_STEPS,
    BUDGET_SMOKE_MIN,
    BUDGET_SMOKE_STEPS,
    CHI_CANDIDATE,
    CHI_KKT_MAX,
    RESIDUAL_WORSEN_FRAC,
    STALL_IMPROVE_FRAC_ABOVE_CAND,
)
from ruban_research_v030.fractional_kkt import audit_geometry_struts  # noqa: E402
from ruban_research_v030.paths import (  # noqa: E402
    BRANCH04,
    OUT,
    SEED_XYZ,
    V021_FINAL,
    V022_FINAL,
    V022_STRUTS,
    V023_DUMP,
)
from ruban_research_v030.remesh import equidistribute, remesh_report  # noqa: E402


def jdump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def load_any(path: Path) -> np.ndarray:
    return load_xyz(path) if path.suffix.lower() == ".xyz" else parse_vect_points(path)


def best_residual_checkpoint_from_v022() -> tuple[Path | None, float | None]:
    """Pick vectfile nearest residual minimum in v0.2.2 logs."""
    rr = (
        ROOT
        / "Outputs_Ruban"
        / "Ruban_R0154_PolishContinue_v0.2.2"
        / "native_rr"
        / "polish_continue"
        / "geom_polish_continue.rr"
    )
    res_path = rr / "logfiles" / "residual.dat"
    vf = rr / "vectfiles"
    if not res_path.is_file() or not vf.is_dir():
        return V022_FINAL if V022_FINAL.is_file() else None, 0.0781909
    rows = []
    for line in res_path.read_text(encoding="utf-8", errors="replace").splitlines():
        p = line.split()
        if len(p) >= 2:
            rows.append((int(float(p[0])), float(p[1])))
    if not rows:
        return V022_FINAL, 0.0781909
    step, chi = min(rows, key=lambda x: x[1])
    # nearest available vect
    cands = sorted(vf.glob("*.vect"))
    if not cands:
        return V022_FINAL, chi
    def step_of(p: Path) -> int:
        try:
            return int(p.stem.split(".")[-1])
        except Exception:
            return 10**9
    nearest = min(cands, key=lambda p: abs(step_of(p) - step))
    return nearest, chi


def scale_to_tube(pts: np.ndarray, a_target: float = A_TARGET) -> np.ndarray:
    """Uniform scale so mean thickness proxy via length not used; RR -a handles analytic.
    For already unit-diameter parents, return copy.
    """
    return np.asarray(pts, dtype=np.float64).copy()


def run_case(
    *,
    exe: Path,
    case_id: str,
    pts: np.ndarray,
    timewarp: bool,
    remesh: bool,
    autoscale: bool,
    stage: str,
    steps: int,
    stop_min: int,
    parent_residual: float | None,
) -> dict:
    work = OUT / "experiments" / case_id / stage
    work.mkdir(parents=True, exist_ok=True)
    if remesh:
        pts_use = equidistribute(pts, len(pts))
        rem = remesh_report(pts, pts_use)
    else:
        pts_use = pts
        rem = {"remeshed": False}
    write_xyz(work / "parent.xyz", pts)
    write_xyz(work / "start.xyz", pts_use)
    args = ["--EqOn", "-s", str(steps), f"--StopResidual={CHI_KKT_MAX}", f"--StopTime={stop_min}"]
    if timewarp:
        args.insert(1, "--Timewarp")
    # EqForceOn intentionally omitted
    log_path = work / "commands.txt"
    with log_path.open("w", encoding="utf-8") as fh:
        m = run_ridgerunner(
            pts_use,
            workdir=work / "rr",
            tag=case_id.lower(),
            exe=exe,
            args=args,
            tube_radius=A_TARGET,
            threads=8,
            autoscale=autoscale,
            log_fh=fh,
        )
    jdump(work / "metrics.json", m)
    jdump(work / "remesh.json", rem)

    result = {
        "case_id": case_id,
        "stage": stage,
        "timewarp": timewarp,
        "remesh": remesh,
        "autoscale": autoscale,
        "returncode": m.get("returncode"),
        "stop_reason": m.get("stop_reason"),
        "elapsed_s": m.get("elapsed_s"),
        "residual": m.get("residual"),
        "rop_rad": m.get("ropelength_rr") or m.get("rop_rad_from_L_over_a"),
        "final_vect": m.get("final_vect"),
        "final_struts": m.get("final_struts"),
        "error": m.get("error"),
        "parent_residual": parent_residual,
        "cmd": m.get("cmd"),
    }
    # Decision helpers
    chi = m.get("residual")
    decision = "OK"
    reason = "completed"
    if m.get("final_vect") is None:
        decision = "FATAL"
        reason = m.get("error") or "missing final.vect"
    elif parent_residual is not None and chi is not None:
        if chi > parent_residual * (1.0 + RESIDUAL_WORSEN_FRAC):
            decision = "WORSENED"
            reason = f"residual {parent_residual} -> {chi}"
        elif parent_residual > 0:
            impr = (parent_residual - chi) / parent_residual
            if chi > CHI_CANDIDATE and impr < STALL_IMPROVE_FRAC_ABOVE_CAND:
                decision = "STALL"
                reason = f"rel_impr={impr:.4f}"
    result["decision"] = decision
    result["decision_reason"] = reason

    # Independent fractional KKT if struts exist
    if m.get("final_vect") and Path(m["final_vect"]).is_file():
        pts_f = parse_vect_points(m["final_vect"])
        struts = m.get("final_struts") if m.get("final_struts") and Path(m["final_struts"]).is_file() else None
        audit = audit_geometry_struts(pts_f, struts, native_residual=chi, fd_samples=1)
        result["independent_chi"] = audit["fractional_kkt"].get("primary_independent_chi")
        result["edge_stats"] = edge_stats(pts_f)
        jdump(work / "kkt_audit.json", audit)
        # checkpoints
        ck = OUT / "checkpoints" / case_id / stage
        ck.mkdir(parents=True, exist_ok=True)
        write_xyz(ck / "final.xyz", pts_f)
        import shutil

        shutil.copy2(m["final_vect"], ck / "final.vect")
        if struts:
            shutil.copy2(struts, ck / "final.struts")
    jdump(work / "result.json", result)
    return result


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "experiments").mkdir(exist_ok=True)
    (OUT / "audit").mkdir(exist_ok=True)
    exe = configure_env(8)

    # Conditioning diagnosis from Phase A artifacts / live recompute
    if V022_FINAL.is_file() and V022_STRUTS.is_file():
        pts = parse_vect_points(V022_FINAL)
        audit = audit_geometry_struts(pts, str(V022_STRUTS), native_residual=0.0781909, fd_samples=2)
        cond = {
            "parent": "v0.2.2_final",
            "n_struts": audit["fractional_kkt"].get("n_struts"),
            "cond_A_half": (audit["fractional_kkt"].get("svd_A_half") or {}).get("cond_A"),
            "corr_max": audit["fractional_kkt"].get("max_abs_column_correlation_A_half"),
            "rank": (audit["fractional_kkt"].get("svd_A_half") or {}).get("numerical_rank"),
            "historical_rcond_v021": 8.28e-8,
            "historical_rcond_v022": 2.97e-9,
            "historical_rcond_v023_region": 3.41e-10,
            "note": (
                "Native Rcond is not assumed equal to cond(A); reported separately. "
                "High column correlation and worsening Rcond accompany LA failure."
            ),
            "v023_failure": (
                "Linear algebra fails even at StepSize ~ 5.8e-10 after repeated tsnnls fallbacks"
                if V023_DUMP.is_file()
                else "dump missing"
            ),
        }
        jdump(OUT / "audit" / "solver_conditioning_report.json", cond)

    best_ckpt, best_chi = best_residual_checkpoint_from_v022()
    parents = {
        "T00": (V022_FINAL, True, False, False, 0.0781909, "v022_final_control"),
        "T01": (V022_FINAL, False, False, False, 0.0781909, "v022_final"),
        "T02": (V022_FINAL, True, True, False, 0.0781909, "v022_final"),
        "T03": (V022_FINAL, False, True, False, 0.0781909, "v022_final"),
        "T04": (best_ckpt, False, True, False, best_chi, "best_v022_residual_ckpt"),
        "T05": (BRANCH04, False, True, False, None, "branch04"),
        "T06": (
            SEED_XYZ if SEED_XYZ.is_file() else None,
            False,
            True,
            True,
            None,
            "analytic_seed_autoscale",
        ),
    }

    smoke_results = []
    for case_id, (path, tw, rem, auto, chi0, label) in parents.items():
        print(f"=== SMOKE {case_id} parent={label} ===")
        if path is None or not Path(path).is_file():
            smoke_results.append({"case_id": case_id, "decision": "MISSING", "parent": label})
            continue
        pts = load_any(Path(path))
        if case_id == "T06":
            pts = ruban_trefoil()
        r = run_case(
            exe=exe,
            case_id=case_id,
            pts=pts,
            timewarp=tw,
            remesh=rem,
            autoscale=auto,
            stage="smoke",
            steps=BUDGET_SMOKE_STEPS,
            stop_min=BUDGET_SMOKE_MIN,
            parent_residual=chi0,
        )
        r["parent_label"] = label
        smoke_results.append(r)
        print(case_id, r["decision"], r.get("residual"), r.get("rop_rad"))

    jdump(OUT / "experiments" / "smoke_matrix.json", {"results": smoke_results})

    # Promote non-fatal non-control cases with residual present to pilot
    pilot_results = []
    for r in smoke_results:
        cid = r["case_id"]
        if cid == "T00":
            continue  # bounded control only
        if r.get("decision") in ("FATAL", "MISSING", "WORSENED"):
            continue
        if r.get("final_vect") is None:
            continue
        print(f"=== PILOT {cid} ===")
        pts = parse_vect_points(r["final_vect"])
        meta = parents[cid]
        pr = run_case(
            exe=exe,
            case_id=cid,
            pts=pts,
            timewarp=meta[1],
            remesh=False,  # already remeshed in smoke if requested
            autoscale=False,
            stage="pilot",
            steps=BUDGET_PILOT_STEPS,
            stop_min=BUDGET_PILOT_MIN,
            parent_residual=r.get("residual"),
        )
        pr["parent_label"] = meta[5]
        pilot_results.append(pr)
        print(cid, pr["decision"], pr.get("residual"), pr.get("rop_rad"))

    jdump(OUT / "experiments" / "pilot_matrix.json", {"results": pilot_results})

    # Full polish only if pilot residual improved and chi < candidate or strong improvement
    full_results = []
    for pr in pilot_results:
        chi = pr.get("residual")
        if pr.get("decision") == "FATAL" or pr.get("final_vect") is None:
            continue
        parent_chi = pr.get("parent_residual")
        eligible = False
        if chi is not None and chi <= CHI_CANDIDATE:
            eligible = True
        elif (
            chi is not None
            and parent_chi is not None
            and parent_chi > 0
            and (parent_chi - chi) / parent_chi >= 0.10
        ):
            eligible = True
        if not eligible:
            continue
        print(f"=== FULL {pr['case_id']} ===")
        pts = parse_vect_points(pr["final_vect"])
        meta = parents[pr["case_id"]]
        fr = run_case(
            exe=exe,
            case_id=pr["case_id"],
            pts=pts,
            timewarp=meta[1],
            remesh=False,
            autoscale=False,
            stage="full",
            steps=BUDGET_FULL_STEPS,
            stop_min=BUDGET_FULL_MIN,
            parent_residual=chi,
        )
        full_results.append(fr)
        print(pr["case_id"], fr["decision"], fr.get("residual"), fr.get("rop_rad"))

    jdump(OUT / "experiments" / "full_matrix.json", {"results": full_results})

    # Solver comparison placeholder (SciPy NNLS already used in Phase A)
    jdump(
        OUT / "audit" / "solver_comparison.json",
        {
            "independent_nnls": "scipy.optimize.nnls (Phase A)",
            "native": "tsnnls 2.5.1 via Ridgerunner",
            "regularised_variants": "NOT_EXECUTED in v0.3.0 pilot scope",
            "note": "No production solver patch applied.",
        },
    )

    # Remeshing summary from smoke cases that remeshed
    rem_reports = []
    for cid in ("T02", "T03", "T04", "T05", "T06"):
        p = OUT / "experiments" / cid / "smoke" / "remesh.json"
        if p.is_file():
            rem_reports.append({"case_id": cid, **json.loads(p.read_text(encoding="utf-8"))})
    jdump(OUT / "audit" / "remeshing_report.json", {"reports": rem_reports})

    # Checkpoint registry
    ckpts = []
    for p in (OUT / "checkpoints").rglob("final.vect"):
        ckpts.append({"path": str(p), "sha256_note": "see file", "stage": p.parent.name, "case": p.parent.parent.name})
    jdump(OUT / "audit" / "checkpoint_registry.json", {"checkpoints": ckpts})

    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "smoke": [
            {
                "case_id": r.get("case_id"),
                "decision": r.get("decision"),
                "residual": r.get("residual"),
                "rop_rad": r.get("rop_rad"),
                "independent_chi": r.get("independent_chi"),
            }
            for r in smoke_results
        ],
        "pilot": [
            {
                "case_id": r.get("case_id"),
                "decision": r.get("decision"),
                "residual": r.get("residual"),
                "rop_rad": r.get("rop_rad"),
                "independent_chi": r.get("independent_chi"),
            }
            for r in pilot_results
        ],
        "full": [
            {
                "case_id": r.get("case_id"),
                "decision": r.get("decision"),
                "residual": r.get("residual"),
                "rop_rad": r.get("rop_rad"),
                "independent_chi": r.get("independent_chi"),
            }
            for r in full_results
        ],
    }
    jdump(OUT / "experiments" / "phase_b_summary.json", summary)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
