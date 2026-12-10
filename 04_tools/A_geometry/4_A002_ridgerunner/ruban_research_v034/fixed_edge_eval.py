"""Fixed-edge evaluation set. No equidistribution; geometry hash unchanged."""

from __future__ import annotations

from typing import Any

import numpy as np

from .constants import HYDRO_FIXED_EDGE_M


def fixed_edge_sample_points(pts: np.ndarray, m: int) -> tuple[np.ndarray, np.ndarray]:
    """Midpoint quadrature on each edge: x_{j,k} = X_j + (k+1/2)/M (X_{j+1}-X_j).

    Returns (samples, weights) with Ne = M * Ng samples and w_{j,k} = ell_j / M.
    """
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    nxt = np.roll(p, -1, axis=0)
    edges = nxt - p
    lengths = np.linalg.norm(edges, axis=1)
    m = int(m)
    if m < 1:
        raise ValueError("M must be >= 1")
    samples = []
    weights = []
    for j in range(n):
        for k in range(m):
            t = (k + 0.5) / m
            samples.append(p[j] + t * edges[j])
            weights.append(float(lengths[j]) / m)
    return np.asarray(samples, dtype=np.float64), np.asarray(weights, dtype=np.float64)


def fixed_edge_ladder_report(pts: np.ndarray, *, delta: float, evaluate) -> dict[str, Any]:
    """Run evaluate(samples, weights) for M in the frozen ladder.

    evaluate must return a dict with at least a scalar 'value' for Δε checks.
    """
    rows = []
    prev = None
    for m in HYDRO_FIXED_EDGE_M:
        samples, weights = fixed_edge_sample_points(pts, m)
        out = evaluate(samples, weights, m)
        value = out.get("value")
        delta_eps = None if prev is None or value is None or prev is None else abs(float(value) - float(prev))
        rows.append({
            "M": int(m),
            "Ne": int(len(samples)),
            "Ng": int(len(pts)),
            "value": value,
            "delta_eps": delta_eps,
            **{k: v for k, v in out.items() if k != "value"},
        })
        prev = value
    return {
        "equidistributed": False,
        "geometry_vertices_unchanged": True,
        "M_ladder": list(HYDRO_FIXED_EDGE_M),
        "rows": rows,
    }
