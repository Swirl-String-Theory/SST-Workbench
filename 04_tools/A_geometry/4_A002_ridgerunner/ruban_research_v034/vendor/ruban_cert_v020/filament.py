"""Ruban filament diagnostics (read-only; not the Ridgerunner objective)."""

from __future__ import annotations

import math

import numpy as np

from .geometry import closed_edge_lengths, total_length
from .normal_residual import legacy_rigid_fit_then_project, normal_relative_equilibrium

R0 = 1.0
GAMMA = 2.0 * math.pi
DELTA = 0.05
LAMBDA = 1.4 + 0.5 * math.log(200.0)  # ~4.049


def discrete_curvature_binormal(p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = len(p)
    h = 2.0 * math.pi / n
    d1 = (np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)) / (2.0 * h)
    d2 = (np.roll(p, -1, axis=0) - 2.0 * p + np.roll(p, 1, axis=0)) / h**2
    speed = np.linalg.norm(d1, axis=1)
    if np.min(speed) < 1e-12:
        raise ValueError("degenerate geometric derivative")
    kappa_b = np.cross(d1, d2) / (speed[:, None] ** 3)
    return kappa_b, speed


def ruban_velocity(
    p: np.ndarray,
    delta: float = DELTA,
    lam: float = LAMBDA,
    gamma: float = GAMMA,
    batch: int = 64,
) -> np.ndarray:
    p = np.asarray(p, dtype=np.float64)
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
    ltilde = lam - math.log(1.0 / delta)
    kappa_b, _ = discrete_curvature_binormal(p)
    return (gamma / (4.0 * math.pi)) * (vel + ltilde * kappa_b)


def kelvin_impulse(p: np.ndarray, gamma: float = GAMMA, rho: float = 1.0) -> dict:
    nxt = np.roll(p, -1, axis=0)
    dX = nxt - p
    mid = 0.5 * (p + nxt)
    I = (rho * gamma / 2.0) * np.cross(mid, dX).sum(axis=0)
    return {
        "impulse_vector": I.tolist(),
        "impulse_magnitude": float(np.linalg.norm(I)),
        "formula": "(rho*Gamma/2) * ∮ X × dX  (mid-point, thin-tube)",
        "rho": rho,
        "Gamma": gamma,
    }


def biot_savart_energy(
    p: np.ndarray,
    gamma: float = GAMMA,
    rho: float = 1.0,
    delta: float = DELTA,
    batch: int = 64,
) -> dict:
    p = np.asarray(p, dtype=np.float64)
    n = len(p)
    nxt = np.roll(p, -1, axis=0)
    dl = nxt - p
    mid = 0.5 * (p + nxt)
    acc = 0.0
    for i0 in range(0, n, batch):
        i1 = min(i0 + batch, n)
        d = mid[i0:i1, None, :] - mid[None, :, :]
        r = np.sqrt(np.sum(d * d, axis=-1) + delta * delta)
        dot = dl[i0:i1] @ dl.T
        acc += np.sum(dot / r)
    prefactor = rho * (gamma**2) / (8.0 * math.pi)
    E = prefactor * acc
    return {
        "energy_biot_savart_regularised": float(E),
        "delta_used": float(delta),
        "rho": float(rho),
        "Gamma": float(gamma),
        "n_edges": n,
        "note": "delta is numerical cutoff, not xi; not full finite-core Euler energy",
    }


def filament_hamiltonian(
    p: np.ndarray,
    *,
    delta: float = DELTA,
    lam: float = LAMBDA,
    gamma: float = GAMMA,
    rho: float = 1.0,
    r0_ref: float = R0,
) -> dict:
    """H = E_BS + (rho Gamma^2 / 4pi) [Lambda - ln(R0/delta)] L

    Separate diagnostic — not the Ridgerunner objective.
    """
    bs = biot_savart_energy(p, gamma=gamma, rho=rho, delta=delta)
    L = total_length(p)
    coeff = (rho * gamma**2) / (4.0 * math.pi)
    li_bracket = lam - math.log(r0_ref / delta)
    li_term = coeff * li_bracket * L
    H = float(bs["energy_biot_savart_regularised"]) + float(li_term)
    return {
        "energy_biot_savart_regularised": bs["energy_biot_savart_regularised"],
        "local_induction_correction": float(li_term),
        "filament_hamiltonian": H,
        "Lambda": lam,
        "delta": delta,
        "R0_ref": r0_ref,
        "Lambda_minus_ln_R0_over_delta": li_bracket,
        "length": L,
        "formula": "H = E_BS + (rho Gamma^2 / 4pi) [Lambda - ln(R0/delta)] L",
        "note": (
            "Discrete implementation is not automatically Hamiltonian; "
            "not used as Ridgerunner objective."
        ),
    }


def run_filament_diagnostics(
    p: np.ndarray,
    *,
    label: str,
    delta: float = DELTA,
    lam: float = LAMBDA,
) -> dict:
    p = np.asarray(p, dtype=np.float64)
    vel = ruban_velocity(p, delta=delta, lam=lam)
    corrected = normal_relative_equilibrium(p, vel)
    legacy = legacy_rigid_fit_then_project(p, vel)
    edges = closed_edge_lengths(p)
    kappa_b, _ = discrete_curvature_binormal(p)
    kappa = np.linalg.norm(kappa_b, axis=1)
    return {
        "label": label,
        "N": int(len(p)),
        "length": total_length(p),
        "edge_cv": float(edges.std() / edges.mean()) if edges.mean() > 0 else None,
        "max_curvature": float(kappa.max()),
        "mean_curvature": float(kappa.mean()),
        "normal_residual_corrected": corrected,
        "legacy_rigid_fit": legacy,
        "kelvin_impulse": kelvin_impulse(p),
        "filament_hamiltonian": filament_hamiltonian(p, delta=delta, lam=lam),
        "parameters": {
            "Gamma": GAMMA,
            "delta": delta,
            "Lambda": lam,
            "local_induction_coefficient": lam - math.log(1.0 / delta),
        },
        "status": {
            "dynamic_stability": "NOT_CERTIFIED",
            "euler_stability": "NOT_TESTED",
            "note": "filament diagnostic only; not geometry certification",
        },
    }
