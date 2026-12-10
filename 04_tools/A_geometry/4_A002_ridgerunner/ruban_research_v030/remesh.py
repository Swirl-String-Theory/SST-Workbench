"""Arclength equidistribution remeshing (closed polygon)."""

from __future__ import annotations

from typing import Any

import numpy as np

from ruban_cert_v020.geometry import edge_stats, total_length


def cumulative_arclength(pts: np.ndarray) -> tuple[np.ndarray, float]:
    e = np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)
    cum = np.zeros(len(pts) + 1, dtype=np.float64)
    cum[1:] = np.cumsum(e)
    return cum, float(cum[-1])


def equidistribute(pts: np.ndarray, n: int | None = None) -> np.ndarray:
    pts = np.asarray(pts, dtype=np.float64)
    n = int(n or len(pts))
    cum, L = cumulative_arclength(pts)
    if L <= 0:
        raise ValueError("degenerate length")
    targets = np.linspace(0.0, L, n, endpoint=False)
    # extend for interpolation
    pts_ext = np.vstack([pts, pts[0]])
    out = np.zeros((n, 3), dtype=np.float64)
    j = 0
    for i, s in enumerate(targets):
        while j < len(cum) - 2 and cum[j + 1] < s:
            j += 1
        seg = cum[j + 1] - cum[j]
        alpha = 0.0 if seg <= 1e-15 else (s - cum[j]) / seg
        out[i] = (1 - alpha) * pts_ext[j] + alpha * pts_ext[j + 1]
    return out


def remesh_report(before: np.ndarray, after: np.ndarray) -> dict[str, Any]:
    sb = edge_stats(before)
    sa = edge_stats(after)
    # registered shape distance after best cyclic shift (coarse)
    n = min(len(before), len(after))
    if len(before) != len(after):
        b = equidistribute(before, n)
        a = after if len(after) == n else equidistribute(after, n)
    else:
        b, a = before, after
    best = float("inf")
    for s in range(0, n, max(1, n // 64)):
        d = float(np.mean(np.linalg.norm(np.roll(a, -s, axis=0) - b, axis=1)))
        best = min(best, d)
    return {
        "n_before": int(len(before)),
        "n_after": int(len(after)),
        "length_before": sb["length"],
        "length_after": sa["length"],
        "length_change": sa["length"] - sb["length"],
        "edge_ratio_before": sb["ell_ratio"],
        "edge_ratio_after": sa["ell_ratio"],
        "edge_cv_before": sb["ell_cv"],
        "edge_cv_after": sa["ell_cv"],
        "mean_vertex_distance_best_shift": best,
        "note": "Topology not certified by invariants here; treat as controlled remesh only.",
    }
