"""Null G06 score when redistribution rejected; re-select G07 winner."""

from __future__ import annotations

from .constants import EXEC_NOT_EXECUTED, GATE_BLOCKED, GATE_FAIL, HIST_S_E04_SMOKE
from .paths import EQMULT_PATCH_EXE, OUT
from .records import jdump, jload
from .rr_jobs import prepare_runtime
from .run_geometry_matrix import _freeze_and_smoke, _parent, _promotion_eligible


def main() -> int:
    prepare_runtime()
    doc = jload(OUT / "experiments" / "geometry_matrix.json")
    by = {r["id"]: r for r in doc["rows"]}

    g06 = dict(by["G06"])
    g06["S"] = None
    g06["chi_complete"] = None
    g06["scientific_status"] = GATE_FAIL
    g06["redistribution_accepted"] = False
    g06["scored_for_promotion"] = False

    e03 = _parent("E03")
    best_beta = 0.5
    g04 = by["G04"]
    g05 = by["G05"]
    scored = [c for c in (g04, g05) if c.get("S") is not None]
    winner = min(scored, key=lambda c: float(c["S"]))
    win_extra = list(winner.get("extra") or ["--EqForceOn", f"--EqMultiplier={best_beta:g}"])
    if winner.get("id") == "G05":
        win_extra = ["--EqForceOn", "--EqMultiplier=0"]
    g07 = _freeze_and_smoke(
        "G07",
        e03,
        EQMULT_PATCH_EXE,
        win_extra,
        notes=f"E03 confirm best of G04-G06 = {winner.get('id')}",
    )
    parent_ref = {
        "S": (doc.get("P00") or {}).get("E04", {}).get("audit", {}).get("S") or HIST_S_E04_SMOKE,
        "chi_complete": (doc.get("P00") or {}).get("E04", {}).get("audit", {}).get("chi_complete"),
        "edge_ratio": (doc.get("P00") or {}).get("E04", {}).get("audit", {}).get("edge_ratio"),
        "edge_cv": (doc.get("P00") or {}).get("E04", {}).get("audit", {}).get("edge_cv"),
    }
    promo_pool = [r for r in (g04, g05, g06, g07) if r.get("S") is not None]
    promo = min(promo_pool, key=lambda r: float(r["S"]))
    g08 = {
        "id": "G08",
        "execution_state": EXEC_NOT_EXECUTED,
        "scientific_status": GATE_BLOCKED,
        "reason": "promotion gate not met (>=10% joint-score improve or new Pareto above uncertainty)",
        "candidate": {k: v for k, v in promo.items() if k != "pts"},
        "parent_ref": parent_ref,
        "promotion_eligible": _promotion_eligible(promo, parent_ref),
    }
    g09 = {
        "id": "G09",
        "execution_state": EXEC_NOT_EXECUTED,
        "scientific_status": GATE_BLOCKED,
        "reason": "N600 exploratory blocked because promotion polish was not executed",
        "formal_ladder": False,
    }
    new_rows = []
    for row in doc["rows"]:
        if row["id"] == "G06":
            new_rows.append(g06)
        elif row["id"] == "G07":
            new_rows.append({k: v for k, v in g07.items() if k != "pts"})
        elif row["id"] == "G08":
            new_rows.append(g08)
        elif row["id"] == "G09":
            new_rows.append(g09)
        else:
            new_rows.append(row)
    doc["rows"] = new_rows
    jdump(OUT / "experiments" / "geometry_matrix.json", doc)
    print(
        f"winner={winner.get('id')} G07_S={g07.get('S')} promo={g08['promotion_eligible']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
