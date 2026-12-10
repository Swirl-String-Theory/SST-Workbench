"""Preregistered active-set ladder. The activation tolerance is not chosen by min chi."""

from __future__ import annotations

from typing import Any

import numpy as np

from .complete_kkt import evaluate_complete_kkt
from .constants import (
    A_TARGET,
    ACTIVE_SET_TOL_LADDER,
    TOL_COMPLEMENTARY_SLACK_REL,
    TOL_CONTACT_ACTIVATION_REL,
    TOL_DUAL_FEAS,
    TOL_PRIMAL_FEAS_REL,
)
from .full_thickness import active_contacts
from .minrad import detect_active_minrad


def _gap_strut(length: float, a_target: float) -> float:
    return (float(length) - 2.0 * a_target) / (2.0 * a_target)


def _pool(pts: np.ndarray, a_target: float) -> dict[str, Any]:
    widest = max(ACTIVE_SET_TOL_LADDER)
    found = active_contacts(
        pts, cutoff=2.0 * a_target * (1.0 + widest), max_contacts=100000
    )
    kinks = detect_active_minrad(pts, a_target=a_target, eps_active=widest * a_target)
    return {"struts": found["struts"], "kinks": kinks, "truncated": bool(found.get("truncated"))}


def sensitivity_ladder(
    pts: np.ndarray,
    *,
    a_target: float = A_TARGET,
    native_residual: float | None = None,
) -> dict[str, Any]:
    pool = _pool(pts, a_target)
    rows = []
    for tol in ACTIVE_SET_TOL_LADDER:
        struts = []
        for s in pool["struts"]:
            gap = _gap_strut(float(s["length"]), a_target)
            if gap <= float(tol):
                struts.append(s)
        truncated_row = len(struts) > 800
        if truncated_row:
            struts = sorted(struts, key=lambda s: float(s["length"]))[:800]
        kinks = []
        for k in pool["kinks"]:
            gap = (float(k["mr"]) - a_target) / a_target
            if gap <= float(tol):
                kinks.append(
                    {
                        "vertex": k["vertex"],
                        "mr": k["mr"],
                        "branch": k["branch"],
                        "multiplier_native": 0.0,
                        "compression": 0.0,
                    }
                )
        data = {
            "struts": struts,
            "kinks": kinks,
            "n_struts": len(struts),
            "n_kinks": len(kinks),
        }
        if struts or kinks:
            kkt = evaluate_complete_kkt(
                pts, data, a_target=a_target, native_residual=native_residual, use_independent_contacts=False
            )
            chi = kkt["chi_complete"]
            slack = kkt.get("complementary_slackness") or {}
        else:
            kkt = None
            chi = 1.0
            slack = {
                "max_cs": 0.0,
                "primal_max_violation": 0.0,
                "dual_min_lambda": 0.0,
                "cs_within_tol": True,
                "primal_within_tol": True,
                "dual_within_tol": True,
            }
        rows.append(
            {
                "tol": float(tol),
                "preregistered_primary": abs(float(tol) - TOL_CONTACT_ACTIVATION_REL) <= 1e-18,
                "n_struts": len(struts),
                "n_kinks": len(kinks),
                "chi_complete": None if chi is None else float(chi),
                "max_cs": slack.get("max_cs"),
                "primal_max_violation": slack.get("primal_max_violation"),
                "dual_min_lambda": slack.get("dual_min_lambda"),
                "cs_within_tol": slack.get("cs_within_tol"),
                "primal_within_tol": slack.get("primal_within_tol"),
                "dual_within_tol": slack.get("dual_within_tol"),
                "shape": None if kkt is None else kkt.get("rigidity_matrix_shape_complete"),
                "kkt_columns_capped": truncated_row,
                "chi_is_upper_bound": truncated_row,
            }
        )
    finite = [r for r in rows if r["chi_complete"] is not None]
    if finite:
        winner = min(finite, key=lambda r: float(r["chi_complete"]))
        min_chi_tol = winner["tol"]
    else:
        min_chi_tol = None
    primary = next(r for r in rows if r["preregistered_primary"])
    return {
        "ladder": rows,
        "primary_tol": TOL_CONTACT_ACTIVATION_REL,
        "primary": primary,
        "min_chi_tol": min_chi_tol,
        "min_chi_tol_was_used": False,
        "selection_rule": "TOL_CONTACT_ACTIVATION_REL frozen before the ladder; argmin chi is reported and discarded",
        "tolerances": {
            "activation_rel": TOL_CONTACT_ACTIVATION_REL,
            "primal_rel": TOL_PRIMAL_FEAS_REL,
            "dual": TOL_DUAL_FEAS,
            "cs_rel": TOL_COMPLEMENTARY_SLACK_REL,
        },
        "pool_truncated": pool["truncated"],
        "minrad_module": "ruban_research_v033.minrad",
    }
