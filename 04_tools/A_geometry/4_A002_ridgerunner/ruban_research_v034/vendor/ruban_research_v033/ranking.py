"""Corrected score. Edge excess is (R-1)/(1.02-1)."""

from __future__ import annotations

import math
from typing import Any

from .constants import CHI_KKT_MAX, EDGE_CV_MAX, EDGE_RATIO_MAX, PROMOTION_CHI_ABS, PROMOTION_EDGE_ABS


def score(chi: float | None, edge_ratio: float | None, edge_cv: float | None) -> float | None:
    if chi is None or edge_ratio is None or edge_cv is None:
        return None
    chi_v, ratio, cv = float(chi), float(edge_ratio), float(edge_cv)
    if not all(math.isfinite(v) for v in (chi_v, ratio, cv)):
        return None
    excess = (ratio - 1.0) / (EDGE_RATIO_MAX - 1.0)
    return float(max(chi_v / CHI_KKT_MAX, excess, cv / EDGE_CV_MAX))


def pareto_above_uncertainty(challenger: dict[str, Any], incumbent: dict[str, Any]) -> bool:
    """True when challenger is not worse beyond uncertainty and strictly better on one axis."""
    keys = (("chi_complete", PROMOTION_CHI_ABS), ("edge_ratio", PROMOTION_EDGE_ABS), ("edge_cv", PROMOTION_EDGE_ABS))
    better = False
    for key, band in keys:
        a = challenger.get(key)
        b = incumbent.get(key)
        if a is None or b is None:
            return False
        if float(a) > float(b) + band:
            return False
        if float(a) < float(b) - band:
            better = True
    return better
