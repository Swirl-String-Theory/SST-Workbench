"""Redistribution safety: thickness, contacts, topology proxy, KKT, eta backtracking."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ruban_cert_v020.geometry import edge_stats
from ruban_cert_v020.normal_residual import unit_tangents
from ruban_cert_v020.topology import approximate_writhe
from ruban_research_v030.remesh import equidistribute
from ruban_research_v031.complete_kkt import evaluate_complete_kkt
from ruban_research_v031.minrad import detect_active_minrad

from .constants import (
    A_TARGET,
    CONTACT_DETECTED,
    ETA_BACKTRACK,
    OBJECTIVE_ORIGINAL,
    REDIST_MAX_MEAN_DISP_OVER_MEAN_EDGE,
    RESIDUAL_WORSEN_FRAC,
    THICKNESS_DROP_FRAC,
    THICKNESS_UNRECOVERABLE_BELOW,
)
from .full_thickness import active_contacts, measure_full_thickness


def _direction(pts: np.ndarray, kind: str) -> tuple[np.ndarray, dict[str, Any]]:
    target = equidistribute(pts, len(pts))
    if kind == "tangential":
        disp = target - pts
        tangents = unit_tangents(pts)
        direction = np.sum(disp * tangents, axis=1, keepdims=True) * tangents
        return direction, {"kind": "tangential_component_of_equidistribution"}
    return target - pts, {"kind": "arclength_equidistribution"}


def _chi(pts: np.ndarray, thi_full: float | None) -> dict[str, Any]:
    cutoff = 2.0 * A_TARGET
    found = active_contacts(pts, cutoff=cutoff)
    kinks = detect_active_minrad(pts, a_target=A_TARGET, eps_active=1e-4)
    data = {
        "struts": found["struts"],
        "kinks": [
            {
                "vertex": k["vertex"],
                "mr": k["mr"],
                "multiplier_native": 0.0,
                "compression": 0.0,
                "branch": k["branch"],
            }
            for k in kinks
        ],
        "n_struts": len(found["struts"]),
        "n_kinks": len(kinks),
    }
    if found["truncated"] or (not found["struts"] and not kinks):
        return {
            "chi_complete": None,
            "contact_status": "COMPLETENESS_UNRESOLVED" if found["truncated"] else "VALID_EMPTY",
            "n_struts": len(found["struts"]),
            "truncated": found["truncated"],
            "objective": OBJECTIVE_ORIGINAL,
        }
    rep = evaluate_complete_kkt(pts, data, use_independent_contacts=True)
    status = CONTACT_DETECTED if (found["struts"] or kinks) and found["search_complete"] else "COMPLETENESS_UNRESOLVED"
    return {
        "chi_complete": rep["chi_complete"],
        "contact_status": status,
        "n_struts": len(found["struts"]),
        "n_kinks": len(kinks),
        "truncated": found["truncated"],
        "objective": OBJECTIVE_ORIGINAL,
        "thi_full_context": thi_full,
    }


def _snapshot(pts: np.ndarray, *, with_kkt: bool) -> dict[str, Any]:
    thick = measure_full_thickness(pts)
    edges = edge_stats(pts)
    writhe = float(approximate_writhe(pts))
    kkt = _chi(pts, thick.get("Thi_full")) if with_kkt else None
    return {
        "Thi_full": thick.get("Thi_full"),
        "thickness_status": thick.get("completeness_status"),
        "edges": edges,
        "writhe": writhe,
        "kkt": kkt,
    }


def _eta_ok(before: dict[str, Any], after: dict[str, Any], move_ratio: float) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if move_ratio > REDIST_MAX_MEAN_DISP_OVER_MEAN_EDGE:
        reasons.append("mean displacement exceeds the frozen ratio")
    thi0 = before.get("Thi_full")
    thi1 = after.get("Thi_full")
    if thi0 is None or thi1 is None:
        reasons.append("full thickness unavailable")
    else:
        if thi1 < thi0 * (1.0 - THICKNESS_DROP_FRAC):
            reasons.append("thickness dropped")
        if thi0 >= THICKNESS_UNRECOVERABLE_BELOW and thi1 < THICKNESS_UNRECOVERABLE_BELOW:
            reasons.append("thickness fell below the unrecoverable floor")
    w0 = before.get("writhe")
    w1 = after.get("writhe")
    if w0 is None or w1 is None or not math.isfinite(w0) or not math.isfinite(w1):
        reasons.append("topology proxy unavailable")
    elif w0 * w1 < 0:
        reasons.append("writhe sign flipped")
    k0 = (before.get("kkt") or {}).get("chi_complete")
    k1 = (after.get("kkt") or {}).get("chi_complete")
    c1 = (after.get("kkt") or {}).get("contact_status")
    if k1 is None or c1 != CONTACT_DETECTED:
        reasons.append("KKT contact evidence incomplete after the move")
    elif k0 is not None and k1 > k0 * (1.0 + RESIDUAL_WORSEN_FRAC) + 1e-8:
        reasons.append("original-objective chi worsened beyond the frozen fraction")
    return (not reasons), reasons


def safe_redistribute(pts: np.ndarray, kind: str = "once") -> tuple[np.ndarray, dict[str, Any]]:
    """Try eta in {1, 1/2, 1/4, 1/8, 1/16}. Reject the move if every eta fails."""
    direction, info = _direction(np.asarray(pts, dtype=np.float64), kind)
    before = _snapshot(pts, with_kkt=True)
    mean_edge = float(before["edges"]["ell_mean"])
    trials = []
    for eta in ETA_BACKTRACK:
        candidate = np.asarray(pts, dtype=np.float64) + float(eta) * direction
        move = float(np.mean(np.linalg.norm(float(eta) * direction, axis=1)))
        ratio = move / mean_edge if mean_edge else float("inf")
        after = _snapshot(candidate, with_kkt=True)
        ok, reasons = _eta_ok(before, after, ratio)
        trials.append(
            {
                "eta": float(eta),
                "accepted": ok,
                "reasons": reasons,
                "move_over_mean_edge": ratio,
                "Thi_full": after.get("Thi_full"),
                "chi_complete": None if after.get("kkt") is None else after["kkt"].get("chi_complete"),
                "writhe": after.get("writhe"),
                "contact_status": None if after.get("kkt") is None else after["kkt"].get("contact_status"),
            }
        )
        if ok:
            info.update(
                {
                    "accepted": True,
                    "eta": float(eta),
                    "etas_tried": [t["eta"] for t in trials],
                    "trials": trials,
                    "move_over_mean_edge": ratio,
                    "thickness_before": before.get("Thi_full"),
                    "thickness_after": after.get("Thi_full"),
                    "chi_before": None if before.get("kkt") is None else before["kkt"].get("chi_complete"),
                    "chi_after": None if after.get("kkt") is None else after["kkt"].get("chi_complete"),
                    "writhe_before": before.get("writhe"),
                    "writhe_after": after.get("writhe"),
                    "objective": OBJECTIVE_ORIGINAL,
                }
            )
            return candidate, info
    info.update(
        {
            "accepted": False,
            "eta": None,
            "etas_tried": list(ETA_BACKTRACK),
            "trials": trials,
            "reject_reason": "every eta failed thickness, contact, topology-proxy, or KKT checks",
        }
    )
    return np.asarray(pts, dtype=np.float64).copy(), info
