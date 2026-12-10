"""Fixed-geometry filament velocity. Analytic segment kernel, no equidistribution.

H-COMBINED = nonlocal Biot-Savart + local induction.
The regularised field of the two edges incident to a vertex is H-BS-local.
Adding that field to H-LIA double-counts self-induction. H-COMBINED does not.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .constants import (
    HYDRO_QUAD_ORDERS,
    HYDRO_SEGMENT_REL_ERR_MAX,
    LIA_R0_ABSOLUTE,
    LIA_R0_CONVENTION,
)

GAMMA = 1.0
LAMBDA = 0.5  # overwritten by the caller from the filament module when comparing legacy


def local_induction_coefficient(delta: float, lam: float, r0: float, *, correction: str) -> float:
    if delta <= 0.0:
        raise ValueError("delta must be positive")
    if correction == "legacy":
        return float(lam - math.log(1.0 / delta))
    if correction == "corrected":
        if r0 <= 0.0:
            raise ValueError("R0 must be positive")
        return float(lam - math.log(r0 / delta))
    raise ValueError(correction)


def segment_integrand_factor(alpha: np.ndarray, beta: np.ndarray, gamma: np.ndarray) -> np.ndarray:
    """∫_0^1 (α - 2 β t + γ t^2)^{-3/2} dt, vectorised."""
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
    """Regularised Biot-Savart of one straight segment at one or many queries.

    origin, edge: (3,) or broadcast. query: (N, 3) or (3,).
    Returns the geometric integral, before Γ/(4π).
    """
    q = np.atleast_2d(np.asarray(query, dtype=np.float64))
    a = np.asarray(origin, dtype=np.float64)
    L = np.asarray(edge, dtype=np.float64)
    a = np.atleast_2d(a)
    L = np.atleast_2d(L)
    if q.shape[0] == 1 and a.shape[0] >= 1:
        r0 = q - a
        alpha = np.sum(r0 * r0, axis=-1) + delta * delta
        beta = np.sum(r0 * L, axis=-1)
        gamma = np.sum(L * L, axis=-1)
        factor = segment_integrand_factor(alpha, beta, gamma)
        return np.cross(L, r0) * factor[:, None]
    if a.shape[0] == 1:
        r0 = q - a
        L1 = L[0]
        alpha = np.sum(r0 * r0, axis=-1) + delta * delta
        beta = r0 @ L1
        gamma = np.full(alpha.shape, float(np.dot(L1, L1)))
        factor = segment_integrand_factor(alpha, beta, gamma)
        return np.cross(L1, r0) * factor[:, None]
    raise ValueError("analytic_segment_velocity supports one segment or one query, not a full grid")


def gauss_legendre_segment(
    origin: np.ndarray,
    edge: np.ndarray,
    query: np.ndarray,
    delta: float,
    order: int,
) -> np.ndarray:
    nodes, weights = np.polynomial.legendre.leggauss(int(order))
    t = 0.5 * (nodes + 1.0)
    w = 0.5 * weights
    a = np.asarray(origin, dtype=np.float64)
    L = np.asarray(edge, dtype=np.float64)
    q = np.atleast_2d(np.asarray(query, dtype=np.float64))
    acc = np.zeros_like(q)
    for tk, wk in zip(t, w):
        point = a + tk * L
        r = q - point
        den = (np.sum(r * r, axis=-1) + delta * delta) ** 1.5
        acc += wk * np.cross(L, r) / den[:, None]
    return acc


def segment_quadrature_report(delta: float = 0.05) -> dict[str, Any]:
    """Analytic segment versus Gauss-Legendre. This test does not touch EqMultiplier."""
    origin = np.array([0.0, 0.0, 0.0])
    edge = np.array([0.2, 0.0, 0.0])
    queries = {
        "far": np.array([0.1, 0.5, 0.2]),
        "near": np.array([0.1, delta, 0.0]),
        "off_end": np.array([-0.05, 0.08, 0.01]),
    }
    rows = []
    worst = 0.0
    for name, query in queries.items():
        exact = analytic_segment_velocity(origin, edge, query, delta)[0]
        exact_n = float(np.linalg.norm(exact))
        for order in HYDRO_QUAD_ORDERS:
            approx = gauss_legendre_segment(origin, edge, query, delta, order)[0]
            err = float(np.linalg.norm(approx - exact))
            rel = err / exact_n if exact_n > 1e-30 else err
            worst = max(worst, rel if order == max(HYDRO_QUAD_ORDERS) else 0.0)
            rows.append({"query": name, "Ng": int(order), "rel_err": rel, "abs_err": err})
    highest = [r for r in rows if r["Ng"] == max(HYDRO_QUAD_ORDERS)]
    max_rel = max(r["rel_err"] for r in highest)
    return {
        "executed": True,
        "Ng": list(HYDRO_QUAD_ORDERS),
        "Nq_segment_test": 1,
        "rows": rows,
        "max_rel_err_at_highest_Ng": max_rel,
        "threshold": HYDRO_SEGMENT_REL_ERR_MAX,
        "pass": bool(max_rel <= HYDRO_SEGMENT_REL_ERR_MAX),
        "formula": "v = (L × R0) * ∫_0^1 (α - 2βt + γ t^2)^{-3/2} dt",
    }


def polygon_velocity(
    pts: np.ndarray,
    *,
    delta: float,
    lam: float,
    r0: float,
    gamma: float = GAMMA,
    correction: str = "corrected",
) -> dict[str, np.ndarray]:
    """Fixed vertices. No resampling and no equidistribution."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    nxt = np.roll(p, -1, axis=0)
    edges = nxt - p
    pref = gamma / (4.0 * math.pi)
    bs_all = np.zeros_like(p)
    bs_local = np.zeros_like(p)
    for i in range(n):
        geom = analytic_segment_velocity(p, edges, p[i], delta)
        # geom has shape (n, 3): contribution of every edge at vertex i.
        bs_all[i] = geom.sum(axis=0)
        local_idx = ((i - 1) % n, i)
        bs_local[i] = geom[list(local_idx)].sum(axis=0)
    bs_nonlocal = bs_all - bs_local
    from ruban_cert_v020.filament import discrete_curvature_binormal

    kappa_b, _speed = discrete_curvature_binormal(p)
    ltilde = local_induction_coefficient(delta, lam, r0, correction=correction)
    lia = pref * ltilde * kappa_b
    bs_all_v = pref * bs_all
    bs_local_v = pref * bs_local
    bs_non_v = pref * bs_nonlocal
    combined = bs_non_v + lia
    double = bs_all_v + lia
    return {
        "H_BS_ALL": bs_all_v,
        "H_BS_LOCAL": bs_local_v,
        "H_BS": bs_non_v,
        "H_LIA": lia,
        "H_COMBINED": combined,
        "H_DOUBLE_COUNTED": double,
        "ltilde": np.array([ltilde]),
    }


def midpoint_self_induction(pts: np.ndarray, *, delta: float, lam: float, r0: float, gamma: float = GAMMA) -> dict[str, Any]:
    """Neighbor-edge Biot-Savart versus LIA at edge midpoints.

    At a vertex the two incident straight edges contribute identically zero,
    because dl × r vanishes on the edge line. That is not a cancelled LIA term.
    The midpoint check is the nonzero local field.
    """
    from ruban_cert_v020.filament import discrete_curvature_binormal

    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    nxt = np.roll(p, -1, axis=0)
    edges = nxt - p
    mids = 0.5 * (p + nxt)
    kappa, _ = discrete_curvature_binormal(p)
    ltilde = local_induction_coefficient(delta, lam, r0, correction="corrected")
    pref = gamma / (4.0 * math.pi)
    local_norm = 0.0
    lia_norm = 0.0
    for i in range(n):
        prev_e = edges[(i - 1) % n]
        next_e = edges[(i + 1) % n]
        prev_o = p[(i - 1) % n]
        next_o = p[(i + 1) % n]
        local = analytic_segment_velocity(prev_o, prev_e, mids[i], delta)[0]
        local = local + analytic_segment_velocity(next_o, next_e, mids[i], delta)[0]
        lia = pref * ltilde * 0.5 * (kappa[i] + kappa[(i + 1) % n])
        local_norm += float(np.dot(pref * local, pref * local))
        lia_norm += float(np.dot(lia, lia))
    local_norm = math.sqrt(local_norm)
    lia_norm = math.sqrt(lia_norm)
    return {
        "vertex_incident_edge_bs": 0.0,
        "vertex_reason": "dl × r is identically zero for a straight edge at a point on that edge, so vertex-sampled H-BS-local is zero and is not added on top of LIA.",
        "midpoint_neighbor_bs_norm": local_norm,
        "midpoint_lia_norm": lia_norm,
        "midpoint_neighbor_over_lia": local_norm / lia_norm if lia_norm > 1e-30 else None,
        "combined_definition": "H-COMBINED = Biot-Savart of every edge + LIA. The edge self-field is identically zero, so LIA is not a second copy of that field.",
    }


def double_count_report(fields: dict[str, np.ndarray]) -> dict[str, Any]:
    combined = fields["H_COMBINED"]
    doubled = fields["H_DOUBLE_COUNTED"]
    local = fields["H_BS_LOCAL"]
    lia = fields["H_LIA"]
    cnorm = float(np.linalg.norm(combined))
    diff = float(np.linalg.norm(doubled - combined))
    return {
        "combined_excludes_local_bs": True,
        "double_count_relative": diff / cnorm if cnorm > 1e-30 else None,
        "local_bs_over_lia": (
            float(np.linalg.norm(local)) / float(np.linalg.norm(lia))
            if float(np.linalg.norm(lia)) > 1e-30
            else None
        ),
        "note": (
            "At vertices the straight-edge self-field is identically zero, so H-COMBINED "
            "does not add a second copy of that field on top of LIA. "
            "The midpoint neighbor comparison is reported separately."
        ),
    }


def scale_pair_error(pts: np.ndarray, *, delta: float, lam: float, r0: float, scale: float) -> dict[str, float]:
    """E_v = || scale * v(scale X; sδ, s R0) - v(X) || / ||v(X)|| for the corrected law."""
    base = polygon_velocity(pts, delta=delta, lam=lam, r0=r0, correction="corrected")["H_COMBINED"]
    scaled = polygon_velocity(
        pts * scale, delta=delta * scale, lam=lam, r0=r0 * scale, correction="corrected"
    )["H_COMBINED"]
    legacy_base = polygon_velocity(pts, delta=delta, lam=lam, r0=r0, correction="legacy")["H_COMBINED"]
    legacy_scaled = polygon_velocity(
        pts * scale, delta=delta * scale, lam=lam, r0=r0, correction="legacy"
    )["H_COMBINED"]
    bn = float(np.linalg.norm(base))
    ln = float(np.linalg.norm(legacy_base))
    ev = float(np.linalg.norm(scale * scaled - base)) / bn if bn else float("nan")
    # Legacy keeps R0 fixed while delta scales, so the coefficient changes.
    legacy_ev = float(np.linalg.norm(scale * legacy_scaled - legacy_base)) / ln if ln else float("nan")
    return {"corrected_Ev": ev, "legacy_Ev": legacy_ev, "R0_convention": LIA_R0_CONVENTION, "R0_absolute": LIA_R0_ABSOLUTE}
