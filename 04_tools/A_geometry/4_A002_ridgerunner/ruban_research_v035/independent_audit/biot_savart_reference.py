"""Independent regularised Biot–Savart segment integration (pure BS chat-audit lane)."""

from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np

from ruban_research_v035.constants import GAMMA_CHAT_AUDIT


def _segment_integrand_factor(alpha: np.ndarray, beta: np.ndarray, gamma: np.ndarray) -> np.ndarray:
    """Closed form for ∫_0^1 (α - 2βt + γt²)^{-3/2} dt."""
    q0 = np.maximum(alpha, 1e-300)
    q1 = np.maximum(alpha - 2.0 * beta + gamma, 1e-300)
    disc = alpha * gamma - beta * beta
    disc = np.where(np.abs(disc) < 1e-300, np.copysign(1e-300, disc + 1e-300), disc)
    return ((gamma - beta) / np.sqrt(q1) + beta / np.sqrt(q0)) / disc


def analytic_segment_velocity(
    origin: np.ndarray,
    edge: np.ndarray,
    query: np.ndarray,
    delta: float,
) -> np.ndarray:
    """Regularised BS geometric integral for one straight segment.

    Parameterises the segment as origin + t * edge, t∈[0,1].
    Returns ∫ cross(edge, x-y(t)) / (|x-y|^2+δ²)^{3/2} dt  (before Γ/(4π)).
    """
    if delta <= 0:
        raise ValueError("delta must be positive")
    o = np.asarray(origin, dtype=np.float64).reshape(3)
    e = np.asarray(edge, dtype=np.float64).reshape(3)
    q = np.atleast_2d(np.asarray(query, dtype=np.float64))
    if float(np.linalg.norm(e)) < 1e-30:
        return np.zeros_like(q)
    r0 = q - o
    alpha = np.sum(r0 * r0, axis=-1) + delta * delta
    beta = r0 @ e
    gamma = float(np.dot(e, e))
    factor = _segment_integrand_factor(alpha, beta, np.full(alpha.shape, gamma))
    return np.cross(e, r0) * factor[:, None]


def polygon_bs_velocity(
    pts: np.ndarray,
    queries: np.ndarray,
    delta: float,
    *,
    gamma: float = GAMMA_CHAT_AUDIT,
) -> np.ndarray:
    p = np.asarray(pts, dtype=np.float64)
    q = np.atleast_2d(np.asarray(queries, dtype=np.float64))
    n = len(p)
    acc = np.zeros_like(q)
    for j in range(n):
        origin = p[j]
        edge = p[(j + 1) % n] - p[j]
        acc += analytic_segment_velocity(origin, edge, q, delta)
    return (gamma / (4.0 * math.pi)) * acc


def gauss_legendre_segment_velocity(
    origin: np.ndarray,
    edge: np.ndarray,
    query: np.ndarray,
    delta: float,
    *,
    order: int = 16,
) -> np.ndarray:
    """Independent quadrature validation of the analytic segment kernel."""
    from numpy.polynomial.legendre import leggauss

    o = np.asarray(origin, dtype=np.float64).reshape(3)
    e = np.asarray(edge, dtype=np.float64).reshape(3)
    x = np.asarray(query, dtype=np.float64).reshape(3)
    xi, w = leggauss(order)
    # Map [-1,1] -> [0,1]
    t = 0.5 * (xi + 1.0)
    wt = 0.5 * w
    acc = np.zeros(3, dtype=np.float64)
    for ti, wi in zip(t, wt):
        y = o + ti * e
        r = x - y
        r2 = float(np.dot(r, r)) + delta * delta
        acc += wi * np.cross(e, r) / (r2 ** 1.5)
    return acc


def validate_analytic_vs_quadrature(delta: float = 0.05) -> dict[str, Any]:
    rng = np.random.default_rng(0)
    origin = rng.normal(size=3)
    edge = rng.normal(size=3)
    query = origin + rng.normal(size=3)
    a = analytic_segment_velocity(origin, edge, query, delta).reshape(3)
    q = gauss_legendre_segment_velocity(origin, edge, query, delta, order=64)
    rel = float(np.linalg.norm(a - q) / (np.linalg.norm(q) + 1e-30))
    return {"rel_err": rel, "ok": rel <= 1.0e-10, "analytic": a.tolist(), "quadrature": q.tolist()}


def fixed_edge_samples(pts: np.ndarray, m: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """X_j + (k+1/2)/M (X_{j+1}-X_j); weights ell_j/M; tangents = segment tangents."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    nxt = np.roll(p, -1, axis=0)
    edges = nxt - p
    lengths = np.linalg.norm(edges, axis=1)
    samples = []
    weights = []
    tangents = []
    for j in range(n):
        ell = float(lengths[j])
        t_hat = edges[j] / ell if ell > 1e-30 else np.zeros(3)
        for k in range(m):
            tau = (k + 0.5) / m
            samples.append(p[j] + tau * edges[j])
            weights.append(ell / m)
            tangents.append(t_hat)
    return (
        np.asarray(samples, dtype=np.float64),
        np.asarray(weights, dtype=np.float64),
        np.asarray(tangents, dtype=np.float64),
    )


def scale_to_length(pts: np.ndarray, L_ref: float) -> np.ndarray:
    p = np.asarray(pts, dtype=np.float64)
    L = float(np.sum(np.linalg.norm(np.roll(p, -1, axis=0) - p, axis=1)))
    return p * (L_ref / L) if L > 0 else p.copy()


def polygonal_thickness_proxy(pts: np.ndarray) -> float:
    """Fallback thickness via min non-adjacent vertex distance / 2 if full method unavailable."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    best = math.inf
    for i in range(n):
        for j in range(i + 2, n if i > 0 else n - 1):
            if abs(i - j) % n <= 1 or abs(i - j) % n >= n - 1:
                continue
            best = min(best, float(np.linalg.norm(p[i] - p[j])))
    return 0.5 * best if math.isfinite(best) else float("nan")


def scale_to_thickness(pts: np.ndarray, thi_ref: float, thi: float) -> np.ndarray:
    p = np.asarray(pts, dtype=np.float64)
    if not (thi > 0 and thi_ref > 0):
        return p.copy()
    return p * (thi_ref / thi)
