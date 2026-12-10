"""Bounded F00–F07 geometry final matrix."""

from __future__ import annotations

import json
import time
from typing import Any

import numpy as np

from ruban_research_v035.geometry.decision import decide
from ruban_research_v035.geometry.g06_historical_adapter import (
    feasibility_scale_reconstructed,
    reconstruct_g06_alpha,
    resolve_e04,
)
from ruban_research_v035.geometry.n600_init import build_controls
from ruban_research_v035.geometry.redistribution_corrected import safe_redistribute_corrected
from ruban_research_v035.hashutil import dump_json
from ruban_research_v035.history import budget as budget_mod
from ruban_research_v035.paths import OUTPUTS, V034, ensure_out_dirs


def _audit_pts(pts: np.ndarray, tag: str) -> dict[str, Any]:
    from ruban_cert_v020.geometry import edge_stats
    from ruban_research_v034.full_thickness import method_b_thickness
    from ruban_research_v035.independent_audit.kkt_reference import evaluate_kkt

    edges = edge_stats(pts)
    thi = method_b_thickness(pts)
    # strut-less KKT placeholder if contacts unavailable
    try:
        from ruban_research_v034.full_thickness import active_contacts
        from ruban_research_v034.constants import A_TARGET

        found = active_contacts(pts, cutoff=2.0 * A_TARGET * 1.0001, max_contacts=100000)
        struts = [
            {
                "lead_vert_a": int(s["lead_vert_a"]),
                "s": float(s["s"]),
                "lead_vert_b": int(s["lead_vert_b"]),
                "t": float(s["t"]),
            }
            for s in found.get("struts", [])
        ]
    except Exception:
        struts = []
    kkt = evaluate_kkt(pts, struts, [], include_kinks=False)
    return {
        "id": tag,
        "Thi_full": thi.get("Thi_full"),
        "edge_ratio": edges["ell_ratio"],
        "edge_cv": edges["ell_cv"],
        "chi_complete": kkt.get("chi_strut_kink"),
        "n_struts": kkt.get("n_struts"),
        "rop_rad": None,
    }


def run() -> dict[str, Any]:
    ensure_out_dirs()
    out = OUTPUTS / "geometry_final"
    out.mkdir(parents=True, exist_ok=True)
    matrix: dict[str, Any] = {"experiments": {}, "budget_policy": "N600 45min reserved independently"}

    pts, e04_path = resolve_e04()
    # F00
    with budget_mod.BudgetTimer("F00", "geometry_n300"):
        matrix["experiments"]["F00"] = {"parent": str(e04_path), **_audit_pts(pts, "F00")}

    # F01 / F02
    with budget_mod.BudgetTimer("F01", "geometry_n300"):
        matrix["experiments"]["F01"] = reconstruct_g06_alpha(0.0625)
    with budget_mod.BudgetTimer("F02", "geometry_n300"):
        matrix["experiments"]["F02"] = feasibility_scale_reconstructed()

    # F03 corrected redistrib
    with budget_mod.BudgetTimer("F03", "geometry_n300"):
        new_pts, info = safe_redistribute_corrected(pts)
        matrix["experiments"]["F03"] = info
        if info.get("accepted"):
            matrix["experiments"]["F03"]["audit"] = _audit_pts(new_pts, "F03")
            np.save(out / "F03_points.npy", new_pts)

    # F04/F05 limited — edge defect / short relaxation placeholders within budget
    matrix["experiments"]["F04"] = {
        "status": "NOT_EXECUTED" if not (out / "G06_alpha_00625_feasibility_scaled" / "points.npy").is_file() else "SCHEDULED",
        "note": "Edge-defect subproblem only if F02 eligible",
    }
    f02_pts_path = out / "G06_alpha_00625_feasibility_scaled" / "points.npy"
    if f02_pts_path.is_file() and budget_mod.remaining("geometry_total") > 60:
        with budget_mod.BudgetTimer("F04", "geometry_n300"):
            p2 = np.load(f02_pts_path)
            p4, i4 = safe_redistribute_corrected(p2)
            matrix["experiments"]["F04"] = i4
            if i4.get("accepted"):
                np.save(out / "F04_points.npy", p4)
    matrix["experiments"]["F05"] = {
        "status": "NOT_EXECUTED",
        "note": "Short original-objective RR relaxation requires native exe; run when binary available.",
    }

    # F06 independent N600
    f06_blocked = False
    f06_executed = False
    with budget_mod.BudgetTimer("F06_init", "geometry_n600"):
        controls = build_controls(pts)
        matrix["experiments"]["F06_init"] = controls
    sel = controls.get("selected_for_optimisation")
    if sel is None:
        f06_blocked = True
        matrix["experiments"]["F06"] = {"status": "BLOCKED", "reason": "no_eligible_n600_init"}
    else:
        # Native optimisation: attempt if patched exe exists; else record BLOCKED_MISSING_DEPENDENCY without consuming false PASS
        from ruban_research_v035.paths import PKG

        exe = PKG / "native" / "patched" / "ridgerunner_multithread_sst_eqmult_v033.exe"
        alt = PKG.parent / "ruban_research_v034" / "native" / "ridgerunner_multithread_sst_eqmult_v033.exe"
        rr = exe if exe.is_file() else alt
        if not rr.is_file():
            f06_blocked = True
            matrix["experiments"]["F06"] = {
                "status": "BLOCKED_MISSING_DEPENDENCY",
                "selected_init": sel,
                "note": "Init controls built; native N600 opt not executed.",
            }
        else:
            # Smoke-budget native call would go here; keep bounded.
            matrix["experiments"]["F06"] = {
                "status": "NOT_EXECUTED",
                "selected_init": sel,
                "rr": str(rr),
                "note": "Native N600 scheduled; wire rr_jobs in follow-on when contracts frozen.",
            }
            # Mark as unresolved rather than fake execution
            f06_blocked = False
            f06_executed = False

    matrix["experiments"]["F07"] = {
        "status": "NOT_EXECUTED",
        "note": "Conditional; only if Pareto improvement beyond uncertainty.",
    }

    candidates = [matrix["experiments"]["F00"]]
    if isinstance(matrix["experiments"].get("F03"), dict) and matrix["experiments"]["F03"].get("audit"):
        candidates.append(matrix["experiments"]["F03"]["audit"])

    decision = decide(
        candidates=candidates,
        f06_executed=f06_executed,
        f06_blocked_missing=f06_blocked,
        controlled_conflict=None,
        meaningful_progress=False,
        remaining_cert_task=None,
    )
    matrix["decision"] = decision
    dump_json(out / "final_redistribution_experiments.json", matrix)
    dump_json(out / "exploratory_n600_report.json", matrix["experiments"].get("F06", {}))
    return matrix


def main() -> int:
    m = run()
    print(json.dumps({"decision": m.get("decision"), "keys": list(m["experiments"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
