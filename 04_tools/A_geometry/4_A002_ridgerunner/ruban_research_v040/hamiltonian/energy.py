"""Regularised filament Hamiltonian H_δ (Rosenhead kernel energy)."""

from __future__ import annotations

import math

import numpy as np

from ruban_research_v040.constants import GAMMA_NORM, RHO_F_NORM


def filament_hamiltonian_delta(
    pts: np.ndarray,
    delta: float,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
) -> float:
    """H_δ = (ρ_f Γ² / 8π) Σ_i Σ_j ∫∫ (dX·dX') / sqrt(|X-X'|²+δ²) on polygonal edges.

    Exact pairwise edge–edge double integral via Gauss–Legendre product rule
    (reference discrete energy). Not claimed identical to continuous H without
    quadrature convergence evidence.
    """
    if delta <= 0:
        raise ValueError("delta must be positive")
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    from numpy.polynomial.legendre import leggauss

    xi, w = leggauss(8)
    t = 0.5 * (xi + 1.0)
    wt = 0.5 * w
    acc = 0.0
    for i in range(n):
        ei = p[(i + 1) % n] - p[i]
        for j in range(n):
            ej = p[(j + 1) % n] - p[j]
            dot_e = float(np.dot(ei, ej))
            for a, wa in zip(t, wt):
                xa = p[i] + a * ei
                for b, wb in zip(t, wt):
                    xb = p[j] + b * ej
                    r2 = float(np.dot(xa - xb, xa - xb)) + delta * delta
                    acc += wa * wb * dot_e / math.sqrt(r2)
    return (rho_f * gamma * gamma / (8.0 * math.pi)) * acc


def directional_variation_from_velocity(
    pts: np.ndarray,
    eta: np.ndarray,
    velocity_at_vertices: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
) -> float:
    """Discrete proxy for ρ_f Γ ∫ η · (X_σ × v) dσ using edge midpoints / PL edges."""
    p = np.asarray(pts, dtype=np.float64)
    e = np.asarray(eta, dtype=np.float64)
    v = np.asarray(velocity_at_vertices, dtype=np.float64)
    n = len(p)
    acc = 0.0
    for i in range(n):
        edge = p[(i + 1) % n] - p[i]
        # Trapezoid on edge for η · (X_σ × v): X_σ ≈ edge (param in [0,1]), dσ factor absorbed
        # Using parameter σ with dX = edge dτ, τ∈[0,1]: ∫ η·(edge × v) dτ
        vi = v[i]
        vip = v[(i + 1) % n]
        ei = e[i]
        eip = e[(i + 1) % n]
        # Midpoint rule on edge
        eta_m = 0.5 * (ei + eip)
        v_m = 0.5 * (vi + vip)
        acc += float(np.dot(eta_m, np.cross(edge, v_m)))
    return rho_f * gamma * acc
