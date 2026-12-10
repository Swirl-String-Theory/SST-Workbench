"""Production Rosenhead Biot–Savart segment kernel (implementation under test).

Uses the boxed closed-form from the v0.4.0 mandate (z/D formulation).
Independent reference lives in independent_audit/ and must not import this module.
"""

from __future__ import annotations

import math

import numpy as np

from ruban_research_v040.constants import GAMMA_NORM


def analytic_segment_velocity_boxed(
    x_j: np.ndarray,
    x_jp1: np.ndarray,
    query: np.ndarray,
    delta: float,
    *,
    gamma: float = GAMMA_NORM,
) -> np.ndarray:
    """Exact regularised BS contribution of one straight segment [X_j, X_{j+1}].

    v_j(x) = (Γ/4π) (t̂ × b)/D * [ z/√(D+z²) − (z−ℓ)/√(D+(z−ℓ)²) ]
    with r = x−X_j, z = r·t̂, b = r − z t̂, D = |b|² + δ².
    """
    if delta <= 0:
        raise ValueError("delta must be positive")
    a = np.asarray(x_j, dtype=np.float64).reshape(3)
    bpt = np.asarray(x_jp1, dtype=np.float64).reshape(3)
    e = bpt - a
    ell = float(np.linalg.norm(e))
    q = np.atleast_2d(np.asarray(query, dtype=np.float64))
    if ell < 1e-30:
        raise ValueError("zero-length segment rejected")
    t_hat = e / ell
    r = q - a
    z = r @ t_hat
    b = r - z[:, None] * t_hat
    D = np.sum(b * b, axis=-1) + delta * delta
    D = np.maximum(D, 1e-300)
    term = z / np.sqrt(D + z * z) - (z - ell) / np.sqrt(D + (z - ell) * (z - ell))
    cross = np.cross(np.broadcast_to(t_hat, q.shape), b)
    geom = cross / D[:, None] * term[:, None]
    return (gamma / (4.0 * math.pi)) * geom


def polygon_bs_velocity_iut(
    pts: np.ndarray,
    queries: np.ndarray,
    delta: float,
    *,
    gamma: float = GAMMA_NORM,
) -> np.ndarray:
    p = np.asarray(pts, dtype=np.float64)
    q = np.atleast_2d(np.asarray(queries, dtype=np.float64))
    n = len(p)
    acc = np.zeros_like(q)
    for j in range(n):
        acc += analytic_segment_velocity_boxed(p[j], p[(j + 1) % n], q, delta, gamma=gamma)
    return acc
