"""Augmented Hamiltonian K = H_δ − U·I − Ω·J and ∇K assembly."""

from __future__ import annotations

from typing import Any

import numpy as np

from ruban_research_v042.constants import GAMMA_NORM, RHO_F_NORM
from ruban_research_v042.hamiltonian.energy import (
    filament_hamiltonian_delta,
    vertex_hamiltonian_gradient,
)
from ruban_research_v042.hamiltonian.impulses import angular_impulse, kelvin_impulse


def kelvin_impulse_jacobian(
    pts: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
) -> np.ndarray:
    """DI: shape (3, N, 3) — ∂I_a / ∂X_i^b.

    For polygonal I = (ρ Γ / 2) Σ_i X_i × (X_{i+1} − X_i)
    = (ρ Γ / 2) Σ_i X_i × X_{i+1}.
    ∂/∂X_k of Σ X_i × X_{i+1}: contrib from i=k-1 and i=k.
    """
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    scale = 0.5 * rho_f * gamma
    jac = np.zeros((3, n, 3), dtype=np.float64)
    # I = scale * Σ_i cross(X_i, X_{i+1})
    # d/dX_k: cross(e_a, X_{k+1}) from term i=k  + cross(X_{k-1}, e_a) from term i=k-1
    # = X_{k+1} × (−e_a)? Wait: d[cross(A,B)]/dA_a = cross(e_a, B); d/dB_a = cross(A, e_a)
    for k in range(n):
        xp = p[(k + 1) % n]
        xm = p[(k - 1) % n]
        for a in range(3):
            ea = np.zeros(3)
            ea[a] = 1.0
            # term i=k: cross(X_k, X_{k+1}) → ∂/∂X_k = cross(e_a, X_{k+1})
            # term i=k-1: cross(X_{k-1}, X_k) → ∂/∂X_k = cross(X_{k-1}, e_a)
            dI = np.cross(ea, xp) + np.cross(xm, ea)
            jac[:, k, a] = scale * dI
    return jac


def angular_impulse_jacobian(
    pts: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
) -> np.ndarray:
    """DJ via central finite differences (smooth polygonal formula). Shape (3, N, 3)."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    h = 1e-7 * max(1.0, float(np.mean(np.linalg.norm(np.roll(p, -1, axis=0) - p, axis=1))))
    jac = np.zeros((3, n, 3), dtype=np.float64)
    for i in range(n):
        for a in range(3):
            e = np.zeros(3)
            e[a] = h
            jp = angular_impulse(p + _embed(n, i, e), gamma=gamma, rho_f=rho_f)
            jm = angular_impulse(p - _embed(n, i, e), gamma=gamma, rho_f=rho_f)
            jac[:, i, a] = (jp - jm) / (2.0 * h)
    return jac


def _embed(n: int, i: int, e: np.ndarray) -> np.ndarray:
    out = np.zeros((n, 3))
    out[i] = e
    return out


def augmented_hamiltonian(
    pts: np.ndarray,
    delta: float,
    U: np.ndarray,
    Omega: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
    order: int = 8,
) -> float:
    """K = H_δ − U·I − Ω·J."""
    H = filament_hamiltonian_delta(pts, delta, gamma=gamma, rho_f=rho_f, order=order)
    I = kelvin_impulse(pts, gamma=gamma, rho_f=rho_f)
    J = angular_impulse(pts, gamma=gamma, rho_f=rho_f)
    return float(H - np.dot(U, I) - np.dot(Omega, J))


def vertex_kinetic_gradient(
    pts: np.ndarray,
    delta: float,
    U: np.ndarray,
    Omega: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
    order: int = 8,
) -> np.ndarray:
    """∇_q K = ∇H − (DI)^T U − (DJ)^T Ω. Returns (N, 3)."""
    gH = vertex_hamiltonian_gradient(pts, delta, gamma=gamma, rho_f=rho_f, order=order)
    DI = kelvin_impulse_jacobian(pts, gamma=gamma, rho_f=rho_f)
    DJ = angular_impulse_jacobian(pts, gamma=gamma, rho_f=rho_f)
    # (DI)^T U: for each vertex i, component b: Σ_a DI[a,i,b] * U[a]
    term_I = np.einsum("aib,a->ib", DI, np.asarray(U, dtype=np.float64))
    term_J = np.einsum("aib,a->ib", DJ, np.asarray(Omega, dtype=np.float64))
    return gH - term_I - term_J


def validate_nabla_K_fd(
    pts: np.ndarray,
    delta: float,
    U: np.ndarray,
    Omega: np.ndarray,
    *,
    h: float = 1e-6,
    order: int = 4,
    max_vertices: int = 8,
) -> dict[str, Any]:
    """Central-FD check of ∇K on a subset of vertices."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    anal = vertex_kinetic_gradient(p, delta, U, Omega, order=order)
    idxs = np.linspace(0, n - 1, num=min(max_vertices, n), dtype=int)
    rels = []
    for i in idxs:
        for a in range(3):
            e = np.zeros(3)
            e[a] = h
            kp = augmented_hamiltonian(p + _embed(n, i, e), delta, U, Omega, order=order)
            km = augmented_hamiltonian(p - _embed(n, i, e), delta, U, Omega, order=order)
            fd = (kp - km) / (2.0 * h)
            den = abs(anal[i, a]) + 1e-30
            rels.append(abs(fd - anal[i, a]) / den)
    return {
        "max_rel_err": float(max(rels)) if rels else None,
        "mean_rel_err": float(np.mean(rels)) if rels else None,
        "n_checked": len(rels),
        "h": h,
    }
