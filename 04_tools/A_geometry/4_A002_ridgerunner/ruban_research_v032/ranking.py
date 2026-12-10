"""Corrected equidistribution score and Pareto front.

v0.3.1 used max(chi/0.005, R/1.02, CV/0.005). The edge term saturates near 1
even for a badly nonuniform polygon. v0.3.2 scores the excess over a uniform
polygon:

    S = max(chi/0.005, (R-1)/(1.02-1), CV/0.005)
"""

from __future__ import annotations

import math
from typing import Any

from .constants import CHI_KKT_MAX, EDGE_CV_MAX, EDGE_RATIO_MAX


def score_v031(chi: float | None, edge_ratio: float | None, edge_cv: float | None) -> float | None:
    if chi is None or edge_ratio is None or edge_cv is None:
        return None
    vals = (float(chi), float(edge_ratio), float(edge_cv))
    if not all(math.isfinite(v) for v in vals):
        return None
    return float(max(vals[0] / CHI_KKT_MAX, vals[1] / EDGE_RATIO_MAX, vals[2] / EDGE_CV_MAX))


def score_v032(chi: float | None, edge_ratio: float | None, edge_cv: float | None) -> float | None:
    if chi is None or edge_ratio is None or edge_cv is None:
        return None
    chi_v = float(chi)
    ratio = float(edge_ratio)
    cv = float(edge_cv)
    if not all(math.isfinite(v) for v in (chi_v, ratio, cv)):
        return None
    excess = (ratio - 1.0) / (EDGE_RATIO_MAX - 1.0)
    return float(max(chi_v / CHI_KKT_MAX, excess, cv / EDGE_CV_MAX))


def scalar_components(chi: float | None, edge_ratio: float | None, edge_cv: float | None) -> dict[str, Any]:
    return {
        "chi_term": None if chi is None else float(chi) / CHI_KKT_MAX,
        "edge_excess_term": None
        if edge_ratio is None
        else (float(edge_ratio) - 1.0) / (EDGE_RATIO_MAX - 1.0),
        "cv_term": None if edge_cv is None else float(edge_cv) / EDGE_CV_MAX,
        "S": score_v032(chi, edge_ratio, edge_cv),
        "S_v031": score_v031(chi, edge_ratio, edge_cv),
    }


def dominates(a: dict[str, float], b: dict[str, float]) -> bool:
    """True when a is no worse than b on chi, edge ratio and CV, and better on one."""
    keys = ("chi_complete", "edge_ratio", "edge_cv")
    better = False
    for key in keys:
        if a[key] > b[key] + 1e-15:
            return False
        if a[key] < b[key] - 1e-15:
            better = True
    return better


def pareto_front(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    feasible = []
    for row in rows:
        if row.get("chi_complete") is None or row.get("edge_ratio") is None or row.get("edge_cv") is None:
            continue
        if not all(math.isfinite(float(row[k])) for k in ("chi_complete", "edge_ratio", "edge_cv")):
            continue
        feasible.append(row)
    front = []
    for row in feasible:
        if any(dominates(other, row) for other in feasible if other is not row):
            continue
        front.append(row)
    front.sort(key=lambda r: float(r.get("S") if r.get("S") is not None else score_v032(
        r["chi_complete"], r["edge_ratio"], r["edge_cv"]
    ) or 1e99))
    return front


def rank_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    decorated = []
    for row in rows:
        item = dict(row)
        item["S"] = score_v032(row.get("chi_complete"), row.get("edge_ratio"), row.get("edge_cv"))
        item["S_v031"] = score_v031(row.get("chi_complete"), row.get("edge_ratio"), row.get("edge_cv"))
        decorated.append(item)
    decorated.sort(key=lambda r: float(r["S"]) if r["S"] is not None else 1e99)
    for i, row in enumerate(decorated, start=1):
        row["rank_v032"] = i
    by_old = sorted(decorated, key=lambda r: float(r["S_v031"]) if r["S_v031"] is not None else 1e99)
    old_rank = {id(row): i for i, row in enumerate(by_old, start=1)}
    for row in decorated:
        row["rank_v031"] = old_rank[id(row)]
    return decorated
