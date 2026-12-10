"""Kelvin impulse I and angular impulse J for closed filaments."""

from __future__ import annotations

import numpy as np

from ruban_research_v042.constants import GAMMA_NORM, RHO_F_NORM


def kelvin_impulse(
    pts: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
) -> np.ndarray:
    """I = (ρ_f Γ / 2) ∮ X × dX  (exact on polygonal edges)."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    acc = np.zeros(3, dtype=np.float64)
    for i in range(n):
        a = p[i]
        b = p[(i + 1) % n]
        # ∫_edge X × dX = ∫_0^1 (a + t(b-a)) × (b-a) dt = a × (b-a) + 0 = a × b - a × a
        acc += np.cross(a, b - a)
    return 0.5 * rho_f * gamma * acc


def angular_impulse(
    pts: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
    origin: np.ndarray | None = None,
) -> np.ndarray:
    """J = -(ρ_f Γ / 2) ∮ |X|^2 dX about a fixed origin."""
    p = np.asarray(pts, dtype=np.float64)
    if origin is not None:
        p = p - np.asarray(origin, dtype=np.float64).reshape(3)
    n = len(p)
    acc = np.zeros(3, dtype=np.float64)
    for i in range(n):
        a = p[i]
        b = p[(i + 1) % n]
        e = b - a
        # ∫_0^1 |a+te|^2 e dt = ∫ (|a|^2 + 2t a·e + t²|e|^2) e dt
        a2 = float(np.dot(a, a))
        ae = float(np.dot(a, e))
        e2 = float(np.dot(e, e))
        acc += (a2 + ae + e2 / 3.0) * e
    return -0.5 * rho_f * gamma * acc


def origin_shift_identity(
    pts: np.ndarray,
    shift: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
) -> dict:
    """Verify J[X+a] = J[X] + a × I."""
    I = kelvin_impulse(pts, gamma=gamma, rho_f=rho_f)
    J0 = angular_impulse(pts, gamma=gamma, rho_f=rho_f)
    J1 = angular_impulse(pts + np.asarray(shift, dtype=np.float64), gamma=gamma, rho_f=rho_f)
    pred = J0 + np.cross(np.asarray(shift, dtype=np.float64), I)
    err = float(np.linalg.norm(J1 - pred) / (np.linalg.norm(pred) + 1e-30))
    return {"rel_err": err, "I": I.tolist(), "J0": J0.tolist(), "J1": J1.tolist(), "pred": pred.tolist()}
