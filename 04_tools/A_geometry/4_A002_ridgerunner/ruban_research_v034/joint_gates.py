"""Scalar joint gate versus local certification. Writhe is not an isotopy certificate."""

from __future__ import annotations

import math
from typing import Any

from .constants import (
    A_TARGET,
    CHI_KKT_MAX,
    CONTACT_DETECTED,
    EDGE_CV_MAX,
    EDGE_RATIO_MAX,
    EPS_ROP_MAX,
    GATE_FAIL,
    GATE_PASS,
    GATE_UNRESOLVED,
    GILBERT_ROP_RAD_3_1,
    OBJECTIVE_ORIGINAL,
)
from .contact_status import kkt_pass_allowed


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def joint_scalar(*, chi, edge_ratio, edge_cv, contact_status: str, objective: str) -> dict[str, Any]:
    measured = {"chi": chi, "edge_ratio": edge_ratio, "edge_cv": edge_cv}
    if not (_finite(chi) and _finite(edge_ratio) and _finite(edge_cv)):
        return {"id": "G_JOINT_SCALAR", "scientific_status": GATE_UNRESOLVED, "measured": measured,
                "reason": "one or more scalar metrics are missing"}
    numbers_pass = float(chi) <= CHI_KKT_MAX and float(edge_ratio) <= EDGE_RATIO_MAX and float(edge_cv) <= EDGE_CV_MAX
    if not numbers_pass:
        return {"id": "G_JOINT_SCALAR", "scientific_status": GATE_FAIL, "measured": measured,
                "reason": "chi, edge ratio, or edge CV is outside its frozen Canon threshold"}
    if not kkt_pass_allowed(contact_status, objective=objective):
        return {"id": "G_JOINT_SCALAR", "scientific_status": GATE_UNRESOLVED, "measured": measured,
                "contact_status": contact_status, "objective": objective,
                "reason": "scalar numbers meet the thresholds but contact evidence does not authorise a KKT pass"}
    return {"id": "G_JOINT_SCALAR", "scientific_status": GATE_PASS, "measured": measured,
            "contact_status": contact_status, "objective": objective,
            "reason": "original-objective chi, edge ratio and edge CV meet the frozen thresholds with detected contacts"}


def ropelength_eps(length, thi_full) -> float | None:
    if not _finite(length) or not _finite(thi_full) or float(thi_full) <= 0:
        return None
    rop = float(length) / float(thi_full)
    return abs(rop - GILBERT_ROP_RAD_3_1) / GILBERT_ROP_RAD_3_1


def joint_local_certification(*, chi, edge_ratio, edge_cv, contact_status, objective, thi_full,
                               thickness_status, length, topology_certificate: bool) -> dict[str, Any]:
    scalar = joint_scalar(chi=chi, edge_ratio=edge_ratio, edge_cv=edge_cv,
                          contact_status=contact_status, objective=objective)
    eps = ropelength_eps(length, thi_full)
    measured = {
        "scalar_status": scalar["scientific_status"],
        "Thi_full": thi_full,
        "thickness_status": thickness_status,
        "eps_Rop": eps,
        "topology_certificate": topology_certificate,
        "writhe_is_not_isotopy": True,
    }
    missing = []
    if thickness_status in (None, "UNRESOLVED", "MinRad_only") or not _finite(thi_full):
        missing.append("full thickness")
    if eps is None:
        missing.append("ropelength")
    if contact_status != CONTACT_DETECTED:
        missing.append("contact completeness")
    if objective != OBJECTIVE_ORIGINAL:
        missing.append("original-objective residual")
    if not topology_certificate:
        missing.append("topology certificate")
    hard_fail = (
        scalar["scientific_status"] == GATE_FAIL
        or (_finite(thi_full) and float(thi_full) < A_TARGET)
        or (eps is not None and float(eps) > EPS_ROP_MAX)
        or thickness_status == "METHODS_DISAGREE"
    )
    if missing and not hard_fail:
        return {
            "id": "G_JOINT_LOCAL_CERTIFICATION",
            "scientific_status": GATE_UNRESOLVED,
            "measured": measured,
            "missing": missing,
            "reason": "local certification needs " + ", ".join(missing) + ". Writhe is not an isotopy certificate.",
        }
    if hard_fail or missing:
        return {
            "id": "G_JOINT_LOCAL_CERTIFICATION",
            "scientific_status": GATE_FAIL if hard_fail else GATE_UNRESOLVED,
            "measured": measured,
            "missing": missing,
            "reason": "thresholds failed" if hard_fail else "evidence missing",
        }
    return {
        "id": "G_JOINT_LOCAL_CERTIFICATION",
        "scientific_status": GATE_PASS,
        "measured": measured,
        "reason": "thickness, ropelength, topology certificate, contacts and scalar gates passed",
    }
