"""Scalar joint gate versus local certification.

G_JOINT_SCALAR uses only chi, edge ratio and edge CV.
G_JOINT_LOCAL_CERTIFICATION also requires full thickness, ropelength,
contact completeness and a topology certificate. A writhe proxy does not
satisfy the topology requirement.
"""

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
    GATE_BLOCKED,
    GATE_FAIL,
    GATE_PASS,
    GATE_UNRESOLVED,
    GILBERT_ROP_RAD_3_1,
    OBJECTIVE_ORIGINAL,
)
from .contact_status import kkt_pass_allowed


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def joint_scalar(
    *,
    chi: float | None,
    edge_ratio: float | None,
    edge_cv: float | None,
    contact_status: str,
    objective: str,
) -> dict[str, Any]:
    measured = {"chi": chi, "edge_ratio": edge_ratio, "edge_cv": edge_cv}
    if not (_finite(chi) and _finite(edge_ratio) and _finite(edge_cv)):
        return {
            "id": "G_JOINT_SCALAR",
            "scientific_status": GATE_UNRESOLVED,
            "measured": measured,
            "reason": "one or more scalar metrics are missing",
        }
    numbers_pass = (
        float(chi) <= CHI_KKT_MAX
        and float(edge_ratio) <= EDGE_RATIO_MAX
        and float(edge_cv) <= EDGE_CV_MAX
    )
    if not numbers_pass:
        return {
            "id": "G_JOINT_SCALAR",
            "scientific_status": GATE_FAIL,
            "measured": measured,
            "reason": "chi, edge ratio, or edge CV is outside its frozen threshold",
        }
    if not kkt_pass_allowed(contact_status, objective=objective):
        return {
            "id": "G_JOINT_SCALAR",
            "scientific_status": GATE_UNRESOLVED,
            "measured": measured,
            "contact_status": contact_status,
            "objective": objective,
            "reason": "scalar numbers meet the thresholds but contact evidence does not authorise a KKT pass",
        }
    return {
        "id": "G_JOINT_SCALAR",
        "scientific_status": GATE_PASS,
        "measured": measured,
        "contact_status": contact_status,
        "objective": objective,
        "reason": "original-objective chi, edge ratio and edge CV meet the frozen thresholds with detected contacts",
    }


def ropelength_eps(length: float | None, thi_full: float | None) -> float | None:
    if not _finite(length) or not _finite(thi_full) or float(thi_full) <= 0:
        return None
    rop = float(length) / float(thi_full)
    return abs(rop - GILBERT_ROP_RAD_3_1) / GILBERT_ROP_RAD_3_1


def joint_local_certification(
    *,
    chi: float | None,
    edge_ratio: float | None,
    edge_cv: float | None,
    contact_status: str,
    objective: str,
    thi_full: float | None,
    thickness_status: str | None,
    length: float | None,
    topology_certificate: bool,
    topology_note: str,
) -> dict[str, Any]:
    scalar = joint_scalar(
        chi=chi,
        edge_ratio=edge_ratio,
        edge_cv=edge_cv,
        contact_status=contact_status,
        objective=objective,
    )
    eps = ropelength_eps(length, thi_full)
    rop = (float(length) / float(thi_full)) if _finite(length) and _finite(thi_full) and float(thi_full) > 0 else None
    measured = {
        "scalar_status": scalar["scientific_status"],
        "Thi_full": thi_full,
        "thickness_status": thickness_status,
        "eps_Rop": eps,
        "Rop_rad": rop,
        "topology_certificate": topology_certificate,
        "contact_status": contact_status,
        "objective": objective,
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
    if missing:
        status = GATE_BLOCKED if "topology certificate" in missing and len(missing) == 1 else GATE_UNRESOLVED
        if any(item != "topology certificate" for item in missing) and "topology certificate" in missing:
            status = GATE_UNRESOLVED
        if thickness_status == "UNRESOLVED" or not _finite(thi_full):
            status = GATE_UNRESOLVED
        return {
            "id": "G_JOINT_LOCAL_CERTIFICATION",
            "scientific_status": status,
            "measured": measured,
            "missing": missing,
            "reason": "local certification needs " + ", ".join(missing) + ". " + topology_note,
        }
    failures = []
    if scalar["scientific_status"] != GATE_PASS:
        failures.append(f"scalar {scalar['scientific_status']}")
    if float(thi_full) < A_TARGET:
        failures.append(f"Thi_full {thi_full} < {A_TARGET}")
    if float(eps) > EPS_ROP_MAX:
        failures.append(f"eps_Rop {eps} > {EPS_ROP_MAX}")
    if thickness_status == "METHODS_DISAGREE":
        failures.append("thickness methods disagree")
    if failures:
        return {
            "id": "G_JOINT_LOCAL_CERTIFICATION",
            "scientific_status": GATE_FAIL,
            "measured": measured,
            "failures": failures,
            "reason": "; ".join(failures),
        }
    return {
        "id": "G_JOINT_LOCAL_CERTIFICATION",
        "scientific_status": GATE_PASS,
        "measured": measured,
        "reason": "thickness, ropelength, topology certificate, contacts and scalar gates passed",
    }
