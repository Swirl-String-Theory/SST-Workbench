"""Polygonal MinRad (vendored logic from v034; lambda handled by caller)."""

from __future__ import annotations

from typing import Any

import numpy as np


def turning_angle(e_minus: np.ndarray, e_plus: np.ndarray) -> float:
    cross = np.cross(e_minus, e_plus)
    return float(np.arctan2(np.linalg.norm(cross), np.dot(e_minus, e_plus)))


def minrad_branches_at(pts: np.ndarray, vertex: int) -> dict[str, Any]:
    n = len(pts)
    i = int(vertex) % n
    im = (i - 1) % n
    ip = (i + 1) % n
    e_m = pts[i] - pts[im]
    e_p = pts[ip] - pts[i]
    ell_m = float(np.linalg.norm(e_m))
    ell_p = float(np.linalg.norm(e_p))
    out: dict[str, Any] = {
        "vertex": i,
        "MinRad": float("inf"),
        "degenerate": False,
        "near_straight": False,
        "near_cusp": False,
    }
    if ell_m < 1e-15 or ell_p < 1e-15:
        out["degenerate"] = True
        out["MinRad"] = 0.0
        return out
    theta = turning_angle(e_m, e_p)
    if abs(theta) < 1e-12:
        out["near_straight"] = True
        return out
    if abs(abs(theta) - np.pi) < 1e-12:
        out["near_cusp"] = True
        out["MinRad"] = 0.0
        return out
    half = 0.5 * theta
    s = float(np.sin(half))
    c = float(np.cos(half))
    if abs(s) < 1e-30:
        out["near_straight"] = True
        return out
    cot = c / s
    r_m = 0.5 * ell_m * cot
    r_p = 0.5 * ell_p * cot
    out["MinRad"] = float(min(r_m, r_p))
    return out


def min_minrad(pts: np.ndarray) -> float | None:
    vals: list[float] = []
    for i in range(len(pts)):
        info = minrad_branches_at(pts, i)
        if info.get("degenerate") or info.get("near_cusp"):
            return 0.0
        if info.get("near_straight"):
            continue
        radius = float(info["MinRad"])
        if np.isfinite(radius):
            vals.append(radius)
    return float(min(vals)) if vals else None
