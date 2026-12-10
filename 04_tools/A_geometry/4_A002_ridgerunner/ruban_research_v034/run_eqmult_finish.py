"""Finish EqMultiplier ladder: missing β∈{0.01,0.05} + force linearity on patched exe."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from ruban_cert_v020.geometry import edge_stats, parse_vect_points
from ruban_research_v030.struts import parse_struts_file_fractional

from .complete_kkt import evaluate_complete_kkt
from .constants import (
    BUDGET_SMOKE_MIN,
    BUDGET_SMOKE_STEPS,
    EQMULT_LADDER,
    EQMULT_PATCH_SHA256,
    EXEC_EXECUTED,
    EXEC_FAILED,
    EXEC_INHERITED,
    EXEC_NOT_EXECUTED,
    GATE_FAIL,
    GATE_PASS,
    GATE_UNRESOLVED,
    MODE_CHECKPOINT,
)
from .contracts import freeze_contract, make_contract
from .eq_force import force_linearity_report
from .paths import CONTRACTS_DIR, EQMULT_PATCH_EXE, OUT, resolve_e04_vect, sibling_struts
from .ranking import score
from .records import jdump, jload, make_gate, sha256_file, sha256_points
from .rr_jobs import prepare_runtime, smoke


def _audit_row(qid: str, metrics: dict, pts: np.ndarray | None) -> dict:
    chi = ratio = cv = digest = None
    if pts is not None:
        digest = sha256_points(pts)
        edges = edge_stats(pts)
        ratio = edges["ell_ratio"]
        cv = edges["ell_cv"]
        strut = Path(metrics["final_struts"]) if metrics.get("final_struts") else None
        data = (
            parse_struts_file_fractional(strut)
            if strut and strut.is_file()
            else {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0}
        )
        if data.get("struts") or data.get("kinks"):
            chi = evaluate_complete_kkt(pts, data, native_residual=metrics.get("residual"))["chi_complete"]
    return {
        "id": qid,
        "execution_state": EXEC_EXECUTED if pts is not None else EXEC_FAILED,
        "logged_eq_coefficient": metrics.get("logged_eq_coefficient"),
        "geometry_sha256": digest,
        "chi_complete": chi,
        "edge_ratio": ratio,
        "edge_cv": cv,
        "S": score(chi, ratio, cv),
        "native_residual": metrics.get("residual"),
        "binary": metrics.get("binary"),
        "final_vect": metrics.get("final_vect"),
        "extra": metrics.get("extra"),
    }


def _run_beta(parent: np.ndarray, parent_sha: str, beta: float, qid: str) -> dict:
    argv = [
        "--EqOn",
        "-s",
        str(BUDGET_SMOKE_STEPS),
        f"--StopTime={int(BUDGET_SMOKE_MIN)}",
        "--EqForceOn",
        f"--EqMultiplier={beta:g}",
    ]
    contract = make_contract(
        experiment_id=qid,
        parent_vect=resolve_e04_vect(),
        parent_sha256=parent_sha,
        contact_sha256=sha256_file(sibling_struts(resolve_e04_vect())),
        executable=EQMULT_PATCH_EXE,
        argv=argv,
        budgets={"steps": BUDGET_SMOKE_STEPS, "stop_time_min": BUDGET_SMOKE_MIN},
        stop_rules={"timewarp": False, "mode": MODE_CHECKPOINT},
        notes="patched EqMultiplier smoke on E04; --EqForceOn --EqMultiplier=β",
    )
    freeze_contract(CONTRACTS_DIR / f"{qid}.json", contract)
    metrics = smoke(
        EQMULT_PATCH_EXE,
        parent,
        OUT / "experiments" / qid / "smoke",
        qid.lower(),
        ["--EqForceOn", f"--EqMultiplier={beta:g}"],
        contract=contract,
    )
    metrics["extra"] = ["--EqForceOn", f"--EqMultiplier={beta:g}"]
    final = metrics.get("final_vect")
    pts = parse_vect_points(final) if final else None
    row = _audit_row(qid, metrics, pts)
    row["beta"] = float(beta)
    row["label"] = f"beta_{beta:g}"
    row["contract"] = str(CONTRACTS_DIR / f"{qid}.json")
    print(
        f"{qid} beta={beta:g} coeff={metrics.get('logged_eq_coefficient')} "
        f"S={row['S']} cv={row['edge_cv']}",
        flush=True,
    )
    return row


def _inherit_v033_ladder() -> list[dict]:
    """Read v0.3.3 Q-series where present; mark missing β as unfinished here."""
    path = (
        Path(__file__).resolve().parents[1]
        / "Outputs_Ruban"
        / "Ruban_R0154_Ridgerunner_Research_v0.3.3"
        / "experiments"
        / "eqmult_q_series.json"
    )
    doc = jload(path, default={}) or {}
    rows = list(doc.get("rows") or [])
    for row in rows:
        row = dict(row)
        row["inherited_from"] = "v0.3.3"
        row["execution_state"] = row.get("execution_state") or EXEC_INHERITED
    return rows


def main() -> int:
    t0 = time.perf_counter()
    prepare_runtime()
    OUT.mkdir(parents=True, exist_ok=True)
    if not EQMULT_PATCH_EXE.is_file():
        jdump(
            OUT / "experiments" / "eqmult_finish.json",
            {"execution_state": EXEC_NOT_EXECUTED, "reason": "patched executable missing"},
        )
        return 1
    exe_hash = sha256_file(EQMULT_PATCH_EXE)
    if exe_hash != EQMULT_PATCH_SHA256:
        raise RuntimeError(f"patched exe sha256 {exe_hash} != frozen {EQMULT_PATCH_SHA256}")

    parent_vect = resolve_e04_vect()
    parent = parse_vect_points(parent_vect)
    parent_sha = sha256_points(parent)

    linearity = force_linearity_report(parent)
    jdump(OUT / "audit" / "eqmult_force_linearity.json", linearity)
    print(
        f"force linearity pass={linearity['pass']} max_rel={linearity['max_rel_err']}",
        flush=True,
    )

    inherited = _inherit_v033_ladder()
    # Standardise intermediate notation: --EqForceOn --EqMultiplier=β
    missing = [0.01, 0.05]
    new_rows = []
    for i, beta in enumerate(missing):
        new_rows.append(_run_beta(parent, parent_sha, beta, f"Q0{7 + i}"))  # Q07=0.01, Q08=0.05

    # Also re-run declared intermediate β with standardised flags for a complete local ladder.
    standardised = []
    for beta in (0.0, 0.10, 0.25, 0.50, 1.0):
        qid = f"Qstd_{beta:g}".replace(".", "p")
        standardised.append(_run_beta(parent, parent_sha, beta, qid))

    completed = {float(r["beta"]): r for r in new_rows + standardised if r.get("beta") is not None}
    ladder_complete = all(any(abs(b - float(k)) < 1e-15 for k in completed) for b in EQMULT_LADDER)

    ranked_all = sorted(
        [r for r in list(completed.values()) if r.get("S") is not None],
        key=lambda r: float(r["S"]),
    )
    # Intermediate β excludes the endpoints 0 (off) and 1 (full EqForceOn).
    ranked_intermediate = [
        r for r in ranked_all if abs(float(r["beta"]) - 0.0) > 1e-15 and abs(float(r["beta"]) - 1.0) > 1e-15
    ]
    best = ranked_intermediate[0] if ranked_intermediate else (ranked_all[0] if ranked_all else None)
    doc = {
        "execution_state": EXEC_EXECUTED,
        "patched_exe": str(EQMULT_PATCH_EXE),
        "patched_sha256": exe_hash,
        "production_untouched": True,
        "ladder_declared": list(EQMULT_LADDER),
        "missing_betas_executed": missing,
        "force_linearity": linearity,
        "inherited_v033_rows": inherited,
        "new_rows": new_rows,
        "standardised_rows": standardised,
        "ladder_complete_local": ladder_complete,
        "best_overall": ranked_all[0] if ranked_all else None,
        "best_intermediate": best,
        "elapsed_s": time.perf_counter() - t0,
        "gates": [
            make_gate(
                gate_id="G_EQMULT_LADDER_COMPLETE",
                description="EqMultiplier ladder includes β∈{0.01,0.05} on patched exe",
                scientific_status=GATE_PASS if ladder_complete else GATE_FAIL,
                execution_state=EXEC_EXECUTED,
                measured={"betas": sorted(completed.keys())},
                threshold=list(EQMULT_LADDER),
            ),
            make_gate(
                gate_id="G_EQMULT_FORCE_LINEARITY",
                description="Independent eqForce linear in β within Float64 tol",
                scientific_status=GATE_PASS if linearity["pass"] else GATE_FAIL,
                execution_state=EXEC_EXECUTED,
                measured=linearity["max_rel_err"],
                threshold=linearity["threshold"],
            ),
        ],
    }
    jdump(OUT / "experiments" / "eqmult_finish.json", doc)
    print(f"eqmult finish best={None if best is None else best.get('id')} S={None if best is None else best.get('S')}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
