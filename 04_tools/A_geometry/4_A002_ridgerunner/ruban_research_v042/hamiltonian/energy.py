"""Regularised filament Hamiltonian H_δ and discrete first variation (v0.4.2)."""

from __future__ import annotations

import math

import numpy as np
from numpy.polynomial.legendre import leggauss

from ruban_research_v042.constants import GAMMA_NORM, RHO_F_NORM
from ruban_research_v042.independent_audit.biot_savart_reference import polygon_bs_velocity


def _gl01(order: int) -> tuple[np.ndarray, np.ndarray]:
    xi, w = leggauss(order)
    u = 0.5 * (xi + 1.0)
    wt = 0.5 * w
    return u, wt


def filament_hamiltonian_delta(
    pts: np.ndarray,
    delta: float,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
    order: int = 8,
) -> float:
    """Discrete H_δ via edge–edge Gauss–Legendre product rule."""
    if delta <= 0:
        raise ValueError("delta must be positive")
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    u, wt = _gl01(order)
    acc = 0.0
    for i in range(n):
        ei = p[(i + 1) % n] - p[i]
        for j in range(n):
            ej = p[(j + 1) % n] - p[j]
            dot_e = float(np.dot(ei, ej))
            for a, wa in zip(u, wt):
                xa = p[i] + a * ei
                for b, wb in zip(u, wt):
                    xb = p[j] + b * ej
                    r2 = float(np.dot(xa - xb, xa - xb)) + delta * delta
                    acc += wa * wb * dot_e / math.sqrt(r2)
    return (rho_f * gamma * gamma / (8.0 * math.pi)) * acc


def historical_midpoint_proxy_variation(
    pts: np.ndarray,
    eta: np.ndarray,
    velocity_at_vertices: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
) -> float:
    """v0.4.0 midpoint proxy retained only for historical regression comparison."""
    p = np.asarray(pts, dtype=np.float64)
    e = np.asarray(eta, dtype=np.float64)
    v = np.asarray(velocity_at_vertices, dtype=np.float64)
    n = len(p)
    acc = 0.0
    for i in range(n):
        edge = p[(i + 1) % n] - p[i]
        eta_m = 0.5 * (e[i] + e[(i + 1) % n])
        v_m = 0.5 * (v[i] + v[(i + 1) % n])
        acc += float(np.dot(eta_m, np.cross(edge, v_m)))
    return rho_f * gamma * acc


def edge_integrated_variation(
    pts: np.ndarray,
    eta: np.ndarray,
    delta: float,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
    order: int = 8,
) -> float:
    """Route 1: DH[η] = ρ_f Γ Σ_j ∫_0^1 η_j(u)·(e_j × v_δ(X_j(u))) du.

    Velocity evaluated directly at each quadrature point (no endpoint interpolation).
    """
    p = np.asarray(pts, dtype=np.float64)
    e = np.asarray(eta, dtype=np.float64)
    n = len(p)
    u, wt = _gl01(order)
    # Batch all edge quadrature points
    xs = []
    metas = []  # (j, uk, wk)
    for j in range(n):
        edge = p[(j + 1) % n] - p[j]
        for uk, wk in zip(u, wt):
            xs.append(p[j] + uk * edge)
            metas.append((j, uk, wk, edge))
    vel = polygon_bs_velocity(p, np.asarray(xs), delta, gamma=gamma)
    acc = 0.0
    for i, (j, uk, wk, edge) in enumerate(metas):
        eta_u = (1.0 - uk) * e[j] + uk * e[(j + 1) % n]
        acc += float(wk * np.dot(eta_u, np.cross(edge, vel[i])))
    return rho_f * gamma * acc


def vertex_hamiltonian_gradient(
    pts: np.ndarray,
    delta: float,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
    order: int = 8,
) -> np.ndarray:
    """∇_{X_i} H via PL basis: accumulate (1-u) and u edge contributions."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    grad = np.zeros_like(p)
    u, wt = _gl01(order)
    xs = []
    metas = []
    for j in range(n):
        edge = p[(j + 1) % n] - p[j]
        for uk, wk in zip(u, wt):
            xs.append(p[j] + uk * edge)
            metas.append((j, uk, wk, edge))
    vel = polygon_bs_velocity(p, np.asarray(xs), delta, gamma=gamma)
    for i, (j, uk, wk, edge) in enumerate(metas):
        g = rho_f * gamma * np.cross(edge, vel[i])
        grad[j] += wk * (1.0 - uk) * g
        grad[(j + 1) % n] += wk * uk * g
    return grad


def directional_from_vertex_gradient(grad: np.ndarray, eta: np.ndarray) -> float:
    return float(np.sum(grad * np.asarray(eta, dtype=np.float64)))


# Back-compat alias used by older validate imports
def directional_variation_from_velocity(
    pts: np.ndarray,
    eta: np.ndarray,
    velocity_at_vertices: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
) -> float:
    return historical_midpoint_proxy_variation(
        pts, eta, velocity_at_vertices, gamma=gamma, rho_f=rho_f
    )
