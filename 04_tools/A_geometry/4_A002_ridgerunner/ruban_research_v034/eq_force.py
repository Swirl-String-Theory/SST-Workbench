"""Independent equilateralization force matching ridgerunner eqForce scaleFactor."""

from __future__ import annotations

from typing import Any

import numpy as np

from ruban_cert_v020.normal_residual import unit_tangents

from .constants import EQMULT_FORCE_LINEARITY_BETAS, TOL_FLOAT64_UNCERTAINTY


def equilateralization_force(pts: np.ndarray, beta: float) -> np.ndarray:
    """Replica of stepper.c eqForce for a single closed component.

    scaleFactor = beta * (goalUsed - lenUsed) with goalUsed = v * avg_edge
    and force = scaleFactor * mean_tangent. Accumulated onto a zero field.
    """
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    nxt = np.roll(p, -1, axis=0)
    lengths = np.linalg.norm(nxt - p, axis=1)
    total = float(np.sum(lengths))
    avg = total / n if n else 0.0
    tangents = unit_tangents(p)
    force = np.zeros_like(p)
    len_used = 0.0
    for v in range(n):
        goal = v * avg
        scale = float(beta) * (goal - len_used)
        force[v] = scale * tangents[v]
        len_used += float(lengths[v])
    return force


def force_linearity_report(pts: np.ndarray) -> dict[str, Any]:
    """Test f_eq(β) ?= β f_eq(1) for β in the frozen force ladder."""
    base = equilateralization_force(pts, 1.0)
    base_norm = float(np.linalg.norm(base))
    rows = []
    worst = 0.0
    for beta in EQMULT_FORCE_LINEARITY_BETAS:
        f = equilateralization_force(pts, beta)
        predicted = float(beta) * base
        abs_err = float(np.linalg.norm(f - predicted))
        rel = abs_err / base_norm if base_norm > 0 else abs_err
        worst = max(worst, rel)
        rows.append({
            "beta": float(beta),
            "force_norm": float(np.linalg.norm(f)),
            "predicted_norm": float(np.linalg.norm(predicted)),
            "abs_err": abs_err,
            "rel_err": rel,
        })
    return {
        "betas": list(EQMULT_FORCE_LINEARITY_BETAS),
        "base_norm_beta1": base_norm,
        "rows": rows,
        "max_rel_err": worst,
        "threshold": TOL_FLOAT64_UNCERTAINTY,
        "pass": bool(worst <= max(TOL_FLOAT64_UNCERTAINTY, 1e-12)),
        "definition": "f_eq(beta) = beta * f_eq(1) from independent eqForce replica",
    }
