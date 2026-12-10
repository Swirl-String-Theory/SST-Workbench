"""Legacy and scale-covariant filament velocities.

Legacy ``ruban_cert_v020.filament.ruban_velocity`` uses

    ltilde = Lambda - ln(1/delta)

which equals Lambda - ln(R0/delta) only when R0 = 1. If delta scales with
the geometry and R0 stays fixed, the local-induction coefficient changes.
The corrected coefficient is Lambda - ln(R0/delta), with R0 scaled with
the geometry in scale-covariance tests.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ruban_cert_v020.filament import (
    DELTA,
    GAMMA,
    LAMBDA,
    R0,
    biot_savart_energy,
    discrete_curvature_binormal,
    kelvin_impulse,
    ruban_velocity,
)

from .constants import R0_REF


def local_induction_coefficient(
    delta: float,
    lam: float = LAMBDA,
    r0: float = R0_REF,
    *,
    correction: str = "corrected",
) -> float:
    if delta <= 0.0:
        raise ValueError("delta must be positive")
    if correction == "legacy":
        return float(lam - math.log(1.0 / delta))
    if correction == "corrected":
        if r0 <= 0.0:
            raise ValueError("R0 must be positive")
        return float(lam - math.log(r0 / delta))
    raise ValueError(f"unknown correction {correction}")


def velocity_components(
    pts: np.ndarray,
    *,
    delta: float = DELTA,
    lam: float = LAMBDA,
    r0: float = R0,
    gamma: float = GAMMA,
    correction: str = "corrected",
    batch: int = 64,
) -> dict[str, Any]:
    """Split nonlocal Biot–Savart and local-induction velocities.

    The discrete Biot–Savart sum matches ``ruban_velocity``. Only the
    scalar local-induction coefficient depends on ``correction``.
    """
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    nxt = np.roll(p, -1, axis=0)
    dl = nxt - p
    mid = (nxt + p) * 0.5
    vel = np.empty_like(p)
    for i in range(0, n, batch):
        sl = slice(i, min(i + batch, n))
        d = p[sl, None, :] - mid[None, :, :]
        den = (np.sum(d * d, axis=-1) + delta**2) ** 1.5
        vel[sl] = (np.cross(dl[None, :, :], d) / den[:, :, None]).sum(axis=1)
    ltilde = local_induction_coefficient(delta, lam, r0, correction=correction)
    kappa_b, _speed = discrete_curvature_binormal(p)
    pref = gamma / (4.0 * math.pi)
    bs = pref * vel
    lia = pref * ltilde * kappa_b
    return {
        "biot_savart": bs,
        "local_induction": lia,
        "total": bs + lia,
        "ltilde": ltilde,
        "delta": float(delta),
        "Lambda": float(lam),
        "R0": float(r0),
        "correction": correction,
        "Gamma": float(gamma),
    }


def filament_velocity(
    pts: np.ndarray,
    *,
    delta: float = DELTA,
    lam: float = LAMBDA,
    r0: float = R0,
    gamma: float = GAMMA,
    correction: str = "corrected",
    batch: int = 64,
) -> np.ndarray:
    return velocity_components(
        pts,
        delta=delta,
        lam=lam,
        r0=r0,
        gamma=gamma,
        correction=correction,
        batch=batch,
    )["total"]


def legacy_velocity_reference(
    pts: np.ndarray,
    *,
    delta: float = DELTA,
    lam: float = LAMBDA,
    gamma: float = GAMMA,
) -> np.ndarray:
    """Call the untouched v0.2.0 implementation."""
    return ruban_velocity(pts, delta=delta, lam=lam, gamma=gamma)


def hamiltonian(
    pts: np.ndarray,
    *,
    delta: float = DELTA,
    lam: float = LAMBDA,
    r0: float = R0,
    gamma: float = GAMMA,
    rho: float = 1.0,
    correction: str = "corrected",
) -> dict[str, Any]:
    bs = biot_savart_energy(pts, gamma=gamma, rho=rho, delta=delta)
    from ruban_cert_v020.geometry import total_length

    length = total_length(pts)
    bracket = local_induction_coefficient(delta, lam, r0, correction=correction)
    coeff = (rho * gamma**2) / (4.0 * math.pi)
    li = coeff * bracket * length
    return {
        "energy_biot_savart_regularised": bs["energy_biot_savart_regularised"],
        "local_induction_correction": float(li),
        "filament_hamiltonian": float(bs["energy_biot_savart_regularised"] + li),
        "Lambda_minus_ln_term": bracket,
        "length": length,
        "delta": float(delta),
        "R0": float(r0),
        "correction": correction,
        "formula": "H = E_BS + (rho Gamma^2 / 4pi) [Lambda - ln(R0/delta)] L",
    }


def impulse(pts: np.ndarray, *, gamma: float = GAMMA, rho: float = 1.0) -> dict[str, Any]:
    return kelvin_impulse(pts, gamma=gamma, rho=rho)
