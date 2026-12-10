"""Immutable thickness-matched candidate. Old strut files are not reused."""

from __future__ import annotations

from typing import Any

import numpy as np

from ruban_cert_v020.geometry import edge_stats, total_length
from ruban_research_v031.complete_kkt import evaluate_complete_kkt
from ruban_research_v031.minrad import detect_active_minrad

from .constants import A_TARGET, CONTACT_COMPLETENESS_UNRESOLVED, CONTACT_DETECTED, OBJECTIVE_ORIGINAL
from .full_thickness import active_contacts, measure_full_thickness


def scale_to_thickness(pts: np.ndarray, thi_full: float, *, a_target: float = A_TARGET) -> tuple[np.ndarray, float]:
    if thi_full is None or not np.isfinite(thi_full) or thi_full <= 0:
        raise ValueError("full thickness is required before feasibility scaling")
    factor = float(a_target) / float(thi_full)
    return np.asarray(pts, dtype=np.float64) * factor, factor


def redetect_and_audit(pts: np.ndarray) -> dict[str, Any]:
    """Contacts come from a new search. Inherited strut rows are not an input."""
    thick = measure_full_thickness(pts)
    thi = thick.get("Thi_full")
    cutoff = 2.0 * A_TARGET
    found = active_contacts(pts, cutoff=cutoff)
    kinks = detect_active_minrad(pts, a_target=A_TARGET, eps_active=1e-4)
    data = {
        "struts": found["struts"],
        "kinks": [
            {
                "vertex": item["vertex"],
                "mr": item["mr"],
                "branch": item["branch"],
                "multiplier_native": 0.0,
                "compression": 0.0,
            }
            for item in kinks
        ],
        "n_struts": len(found["struts"]),
        "n_kinks": len(kinks),
        "origin": "independent_redetection",
    }
    if found["truncated"] or thick.get("completeness_status") == "METHODS_DISAGREE":
        contact_status = CONTACT_COMPLETENESS_UNRESOLVED
        chi = None
    elif data["n_struts"] or data["n_kinks"]:
        contact_status = CONTACT_DETECTED if found["search_complete"] else CONTACT_COMPLETENESS_UNRESOLVED
        rep = evaluate_complete_kkt(pts, data, use_independent_contacts=True)
        chi = rep["chi_complete"]
    else:
        contact_status = "VALID_EMPTY"
        chi = None
    edges = edge_stats(pts)
    return {
        "thickness": thick,
        "Thi_full": thi,
        "contact_status": contact_status,
        "n_struts_detected": data["n_struts"],
        "n_kinks_detected": data["n_kinks"],
        "contacts_truncated": found["truncated"],
        "chi_original": chi,
        "objective": OBJECTIVE_ORIGINAL,
        "edge_ratio": edges["ell_ratio"],
        "edge_cv": edges["ell_cv"],
        "length": total_length(pts),
        "inherited_struts_reused": False,
    }
