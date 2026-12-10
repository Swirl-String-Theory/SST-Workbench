"""Shared evidence records. A non-executed test cannot be PASS."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from ruban_cert_v020.geometry import edge_stats, sha256_file, total_length
from ruban_research_v030.struts import strut_endpoints

from .constants import (
    A_TARGET,
    D_TARGET,
    EDGE_CV_MAX,
    EDGE_RATIO_MAX,
    EPS_ROP_MAX,
    EXEC_EXECUTED,
    EXEC_INHERITED,
    GATE_BLOCKED,
    GATE_PASS,
    GILBERT_ROP_RAD_3_1,
)
from .minrad import minrad_branches_at


def jdump(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str) + "\n", encoding="utf-8")


def jload(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def file_sha(path: Path | None) -> str | None:
    if path is None or not Path(path).is_file():
        return None
    return sha256_file(path)


def sha256_points(pts: np.ndarray) -> str:
    arr = np.ascontiguousarray(pts, dtype=np.float64)
    return hashlib.sha256(arr.tobytes()).hexdigest()


def make_gate(
    *,
    gate_id: str,
    description: str,
    scientific_status: str,
    execution_state: str,
    metric: str | None = None,
    definition: str | None = None,
    threshold: Any = None,
    threshold_source: str | None = None,
    measured: Any = None,
    uncertainty: Any = None,
    candidate_id: str | None = None,
    hypothesis: str | None = None,
    evidence_paths: list[str] | None = None,
    reason: str | None = None,
    measurement_origin: str | None = None,
    dependencies: list[str] | None = None,
) -> dict[str, Any]:
    status = scientific_status
    note = reason
    if status == GATE_PASS and execution_state not in (EXEC_EXECUTED, EXEC_INHERITED):
        status = GATE_BLOCKED
        note = ((note + " | ") if note else "") + "PASS refused because the test was not executed"
    if status == GATE_PASS and execution_state == EXEC_INHERITED and not evidence_paths:
        status = "UNRESOLVED"
        note = ((note + " | ") if note else "") + "inherited PASS refused without an evidence path"
    return {
        "id": gate_id,
        "description": description,
        "candidate_id": candidate_id,
        "hypothesis": hypothesis,
        "metric": metric,
        "definition": definition,
        "threshold": threshold,
        "threshold_source": threshold_source,
        "measured": measured,
        "numerical_uncertainty": uncertainty,
        "scientific_status": status,
        "execution_state": execution_state,
        "dependencies": dependencies or [],
        "evidence_paths": evidence_paths or [],
        "reason": note,
        "measurement_origin": measurement_origin,
    }


def compare_le(measured: float | None, threshold: float, *, executed: bool = True) -> str:
    if not executed:
        return GATE_BLOCKED
    if measured is None or not isinstance(measured, (int, float)) or not math.isfinite(float(measured)):
        return "UNRESOLVED"
    return GATE_PASS if float(measured) <= threshold else "FAIL"


def last_logfile_value(path: Path) -> float | None:
    if not path.is_file():
        return None
    last = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            try:
                last = float(parts[-1])
            except ValueError:
                continue
    return last


def independent_thickness(pts: np.ndarray, strut_data: dict[str, Any] | None) -> dict[str, Any]:
    """Polygonal thickness proxy: min(MinRad, half strut separation).

    This is not a replacement for an octrope Thi_p log when that log exists.
    """
    radii = []
    for i in range(len(pts)):
        info = minrad_branches_at(pts, i)
        if info.get("degenerate") or info.get("near_colinear"):
            continue
        radii.append(float(info["MinRad"]))
    minrad = float(min(radii)) if radii else None
    half_strut = None
    min_strut = None
    if strut_data and strut_data.get("n_struts"):
        vals = []
        for strut in strut_data.get("struts") or []:
            p, q = strut_endpoints(pts, strut)
            vals.append(float(np.linalg.norm(p - q)))
        if vals:
            min_strut = float(min(vals))
            half_strut = 0.5 * min_strut
    pieces = [v for v in (minrad, half_strut) if v is not None and math.isfinite(v)]
    thi = float(min(pieces)) if pieces else None
    return {
        "Thi_p_proxy": thi,
        "min_MinRad": minrad,
        "min_strut_distance": min_strut,
        "half_min_strut_distance": half_strut,
        "definition": "min(min_i MinRad_i, 0.5 * min reconstructed strut length)",
        "not_octrope": True,
    }


def ropelength_block(
    pts: np.ndarray,
    *,
    thi_p: float | None,
    thi_origin: str,
) -> dict[str, Any]:
    length = total_length(pts)
    edges = edge_stats(pts)
    rop_target = length / A_TARGET
    rop_rad = (length / thi_p) if thi_p and thi_p > 0 else None
    rop_d = (length / (2.0 * thi_p)) if thi_p and thi_p > 0 else None
    eps = (
        abs(rop_rad - GILBERT_ROP_RAD_3_1) / GILBERT_ROP_RAD_3_1
        if rop_rad is not None
        else None
    )
    return {
        "L": length,
        "a_target": A_TARGET,
        "D_target": D_TARGET,
        "Thi_p": thi_p,
        "Thi_p_origin": thi_origin,
        "Rop_target_L_over_a": rop_target,
        "Rop_rad_L_over_Thi": rop_rad,
        "Rop_D_L_over_2Thi": rop_d,
        "gilbert_reference": GILBERT_ROP_RAD_3_1,
        "eps_Rop_using_actual_Thi": eps,
        "eps_Rop_threshold": EPS_ROP_MAX,
        "edge_ratio": edges["ell_ratio"],
        "edge_cv": edges["ell_cv"],
        "edge_ratio_threshold": EDGE_RATIO_MAX,
        "edge_cv_threshold": EDGE_CV_MAX,
        "edge_stats": edges,
        "J_eq": edges["ell_cv"] ** 2,
        "J_eq_note": "population CV squared",
    }


def strict_thickness_status(thi_p: float | None) -> str:
    if thi_p is None or not math.isfinite(thi_p):
        return "UNRESOLVED"
    if thi_p >= A_TARGET:
        return GATE_PASS
    return "FAIL"


def eq_score(chi: float | None, edge_ratio: float | None, edge_cv: float | None) -> float | None:
    if chi is None or edge_ratio is None or edge_cv is None:
        return None
    if not all(math.isfinite(v) for v in (chi, edge_ratio, edge_cv)):
        return None
    from .constants import CHI_KKT_MAX

    return float(
        max(chi / CHI_KKT_MAX, edge_ratio / EDGE_RATIO_MAX, edge_cv / EDGE_CV_MAX)
    )
