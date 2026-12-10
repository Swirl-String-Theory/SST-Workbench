"""Conservative thickness scaling. Fixed-radius and scale-invariant stationarity are separate."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ruban_cert_v020.geometry import edge_stats, total_length

from .active_set import sensitivity_ladder
from .constants import A_TARGET, OBJECTIVE_ORIGINAL, TOL_PRIMAL_FEAS_REL
from .full_thickness import measure_full_thickness


def thickness_lower_bound(report: dict[str, Any]) -> float | None:
    """Smallest finite thickness estimate. Scaling by this is the conservative choice."""
    keys = (
        "method_A_Thi",
        "method_B_Thi",
        "Thi_full",
        "minrad_over_lambda",
        "min_global_self_distance_over_2",
    )
    vals = []
    for key in keys:
        value = report.get(key)
        if isinstance(value, (int, float)) and math.isfinite(float(value)) and float(value) > 0:
            vals.append(float(value))
    return min(vals) if vals else None


def scale_to_lower_bound(pts: np.ndarray, thi_lower: float, *, a_target: float = A_TARGET) -> tuple[np.ndarray, float]:
    if not math.isfinite(thi_lower) or thi_lower <= 0:
        raise ValueError("a positive thickness lower bound is required")
    factor = float(a_target) / float(thi_lower)
    return np.asarray(pts, dtype=np.float64) * factor, factor


def conservative_feasibility(pts: np.ndarray, *, native_logfile=None) -> dict[str, Any]:
    before = measure_full_thickness(pts, native_logfile=native_logfile)
    lower = thickness_lower_bound(before)
    if lower is None:
        return {
            "execution_state": "FAILED_EXECUTION",
            "reason": "no positive thickness estimate",
            "thickness_before": before,
        }
    scaled, factor = scale_to_lower_bound(pts, lower)
    after = measure_full_thickness(scaled)
    # Fixed-radius stationarity: constraints written at absolute a_target on the scaled curve.
    fixed = sensitivity_ladder(scaled, a_target=A_TARGET)
    # Scale-invariant stationarity: the same shape at its own thickness, targets = Thi_lower.
    invariant = sensitivity_ladder(pts, a_target=lower)
    edges = edge_stats(scaled)
    thi_after = after.get("Thi_full")
    feasible = (
        thi_after is not None
        and math.isfinite(float(thi_after))
        and float(thi_after) + TOL_PRIMAL_FEAS_REL >= A_TARGET
    )
    return {
        "execution_state": "EXECUTED",
        "objective": OBJECTIVE_ORIGINAL,
        "Thi_lower_bound": lower,
        "Thi_full_before": before.get("Thi_full"),
        "thickness_before_status": before.get("completeness_status"),
        "scale_factor_s": factor,
        "s_definition": "a_target / Thi_lower_bound",
        "Thi_full_after": thi_after,
        "thickness_after_status": after.get("completeness_status"),
        "fixed_radius_feasible": bool(feasible),
        "fixed_radius_stationarity": fixed["primary"],
        "scale_invariant_stationarity": invariant["primary"],
        "fixed_radius_chi": (fixed["primary"] or {}).get("chi_complete"),
        "scale_invariant_chi": (invariant["primary"] or {}).get("chi_complete"),
        "stationarity_are_separate": True,
        "edge_ratio": edges["ell_ratio"],
        "edge_cv": edges["ell_cv"],
        "length_scaled": total_length(scaled),
        "inherited_struts_reused": False,
        "scaled_points_kept_by_caller": True,
        "minrad_module": "ruban_research_v033.minrad",
    }
