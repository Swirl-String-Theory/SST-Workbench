"""Corrected projected, arc-length-weighted normal relative-equilibrium residual."""

from __future__ import annotations

import numpy as np


def unit_tangents(pts: np.ndarray) -> np.ndarray:
    d = np.roll(pts, -1, axis=0) - np.roll(pts, 1, axis=0)
    nrm = np.linalg.norm(d, axis=1, keepdims=True)
    nrm = np.maximum(nrm, 1e-30)
    return d / nrm


def edge_weights(pts: np.ndarray) -> np.ndarray:
    """Arc-length quadrature weights at vertices (mean of adjacent half-edges)."""
    e = np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)
    return 0.5 * (e + np.roll(e, 1))


def project_normal(vecs: np.ndarray, tangents: np.ndarray) -> np.ndarray:
    dots = np.sum(vecs * tangents, axis=1, keepdims=True)
    return vecs - dots * tangents


def normal_relative_equilibrium(
    pts: np.ndarray,
    vel: np.ndarray,
) -> dict:
    """Solve min_{U,Ω} Σ w_i |P_⊥(v_i - U - Ω×(X_i-X_c))|^2 directly.

    Returns epsilon_perp and best rigid motion in the normal plane.
    """
    pts = np.asarray(pts, dtype=np.float64)
    vel = np.asarray(vel, dtype=np.float64)
    n = len(pts)
    if n < 3:
        raise ValueError("need >= 3 points")

    xc = pts.mean(axis=0)
    x = pts - xc
    t = unit_tangents(pts)
    w = edge_weights(pts)

    # Design for each point: [I_3 | -[x]_x] acting on (U, Ω), then project normal.
    # Unknowns: 6. Build normal equations with weights.
    AWA = np.zeros((6, 6), dtype=np.float64)
    AWb = np.zeros(6, dtype=np.float64)
    for i in range(n):
        xi = x[i]
        # 3x6: columns for U (I) and Ω (skew)
        M = np.zeros((3, 6), dtype=np.float64)
        M[:, 0:3] = np.eye(3)
        M[0, 4] = xi[2]
        M[0, 5] = -xi[1]
        M[1, 3] = -xi[2]
        M[1, 5] = xi[0]
        M[2, 3] = xi[1]
        M[2, 4] = -xi[0]
        # P_perp M
        ti = t[i]
        P = np.eye(3) - np.outer(ti, ti)
        PM = P @ M
        wi = float(w[i])
        AWA += wi * (PM.T @ PM)
        AWb += wi * (PM.T @ (P @ vel[i]))

    try:
        coef = np.linalg.solve(AWA, AWb)
    except np.linalg.LinAlgError:
        coef, *_ = np.linalg.lstsq(AWA, AWb, rcond=None)

    U = coef[:3]
    Omega = coef[3:]
    # Reconstruct fitted velocity and residual
    fit = np.empty_like(vel)
    for i in range(n):
        xi = x[i]
        fit[i] = U + np.cross(Omega, xi)
    resid = project_normal(vel - fit, t)
    v_n = project_normal(vel, t)

    num = float(np.sum(w * np.sum(resid * resid, axis=1)))
    den = float(np.sum(w * np.sum(v_n * v_n, axis=1)))
    if den <= 1e-30:
        eps = float("nan")
        den_note = "degenerate normal-velocity denominator"
    else:
        eps = float(math_sqrt(num / den))
        den_note = "ok"

    return {
        "epsilon_perp": eps,
        "translation_U": U.tolist(),
        "angular_rate_Omega": Omega.tolist(),
        "numerator": num,
        "denominator": den,
        "denominator_note": den_note,
        "method": "projected_arc_length_weighted_direct_normal_fit",
    }


def math_sqrt(x: float) -> float:
    import math

    return math.sqrt(x)


def legacy_rigid_fit_then_project(pts: np.ndarray, vel: np.ndarray) -> dict:
    """Original Grok approach: full rigid LS then project residual (for comparison)."""
    x = pts - pts.mean(axis=0)
    n = len(x)
    m = np.zeros((n, 3, 6), dtype=float)
    m[:, :, :3] = np.eye(3)
    m[:, 0, 4] = x[:, 2]
    m[:, 0, 5] = -x[:, 1]
    m[:, 1, 3] = -x[:, 2]
    m[:, 1, 5] = x[:, 0]
    m[:, 2, 3] = x[:, 1]
    m[:, 2, 4] = -x[:, 0]
    coef, *_ = np.linalg.lstsq(m.reshape((-1, 6)), vel.reshape(-1), rcond=None)
    fit = (m.reshape((-1, 6)) @ coef).reshape((-1, 3))
    residual_vec = vel - fit
    tangent = unit_tangents(pts)
    normal = project_normal(residual_vec, tangent)
    vnorm = max(float(np.linalg.norm(vel)), 1e-30)
    return {
        "rigid_relative_residual": float(np.linalg.norm(residual_vec) / vnorm),
        "normal_relative_residual_legacy": float(np.linalg.norm(normal) / vnorm),
        "translation": coef[:3].tolist(),
        "angular_rate": coef[3:].tolist(),
        "velocity_norm": float(np.linalg.norm(vel)),
        "method": "legacy_full_rigid_ls_then_project",
    }
