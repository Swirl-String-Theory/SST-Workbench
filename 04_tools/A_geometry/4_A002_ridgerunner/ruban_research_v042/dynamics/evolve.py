"""Phase F: DYN-A baseline — matched δ/Thi, dtau ladder, SO(3)/SE(3), conservation."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from ruban_research_v042.constants import DT_TAU_LADDER, GAMMA_NORM, TAU_PILOT, TAU_SMOKE
from ruban_research_v042.geometry.loaders import circular_ring, polygon_length, resolve_r512_analytic, resolve_t300
from ruban_research_v042.hashutil import dump_json, sha256_array
from ruban_research_v042.hamiltonian.energy import filament_hamiltonian_delta
from ruban_research_v042.hamiltonian.impulses import angular_impulse, kelvin_impulse
from ruban_research_v042.independent_audit.biot_savart_reference import polygon_bs_velocity
from ruban_research_v042.paths import OUTPUTS, ensure_out_dirs
from ruban_research_v042.thickness.true_thickness import measure_true_thickness


def rhs(pts: np.ndarray, delta: float) -> np.ndarray:
    return polygon_bs_velocity(pts, pts, delta, gamma=GAMMA_NORM)


def rk4_step(pts: np.ndarray, delta: float, dt: float) -> np.ndarray:
    k1 = rhs(pts, delta)
    k2 = rhs(pts + 0.5 * dt * k1, delta)
    k3 = rhs(pts + 0.5 * dt * k2, delta)
    k4 = rhs(pts + dt * k3, delta)
    return pts + (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)


def kabsch_so3(P: np.ndarray, Q: np.ndarray) -> np.ndarray:
    """Optimal rotation R with det=+1 mapping Q→P (both centred)."""
    H = Q.T @ P
    U, _, Vt = np.linalg.svd(H)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1, :] *= -1
        R = Vt.T @ U.T
    return R


def se3_shape_error(pts: np.ndarray, pts0: np.ndarray, L_star: float) -> dict[str, float]:
    c = pts.mean(axis=0)
    c0 = pts0.mean(axis=0)
    a = pts - c
    b = pts0 - c0
    # best cyclic shift
    n = len(pts)
    best = 1e300
    best_R = np.eye(3)
    best_shift = 0
    for shift in range(0, n, max(1, n // 32)):
        bb = np.roll(b, shift, axis=0)
        R = kabsch_so3(a, bb)
        err = float(np.sqrt(np.mean(np.sum((a - bb @ R.T) ** 2, axis=1))))
        if err < best:
            best = err
            best_R = R
            best_shift = shift
    return {
        "d_shape_SO3": best / L_star,
        "det_R": float(np.linalg.det(best_R)),
        "shift": float(best_shift),
        "translation_norm": float(np.linalg.norm(c - c0)) / L_star,
    }


def evolve_trajectory(
    pts0: np.ndarray,
    *,
    label: str,
    tau_max: float,
    dtau: float,
    delta: float | None = None,
) -> dict[str, Any]:
    L0 = polygon_length(pts0)
    L_star = L0
    v_star = abs(GAMMA_NORM) / L_star
    t_star = L_star**2 / abs(GAMMA_NORM)
    if delta is None:
        th = measure_true_thickness(pts0, prefer_native=False)
        thi = th.get("Thi_p")
        delta = 0.05 * float(thi) if thi and thi > 0 else 0.05 * L0
    H_star = abs(GAMMA_NORM) ** 2 * L_star
    I_star = abs(GAMMA_NORM) * L_star**2
    J_star = abs(GAMMA_NORM) * L_star**3

    pts = pts0.copy()
    H0 = filament_hamiltonian_delta(pts, delta, order=2)
    I0 = kelvin_impulse(pts)
    J0 = angular_impulse(pts)

    n_steps = max(1, int(round(tau_max / dtau)))
    dt = dtau * t_star
    samples = []
    record_steps = {0, n_steps // 2, n_steps}
    for step in range(n_steps + 1):
        tau = step * dtau
        if step > 0:
            pts = rk4_step(pts, delta, dt)
        if step in record_steps:
            H = filament_hamiltonian_delta(pts, delta, order=2)
            I = kelvin_impulse(pts)
            J = angular_impulse(pts)
            sh = se3_shape_error(pts, pts0, L_star)
            samples.append(
                {
                    "step": step,
                    "tau": tau,
                    "E_H": abs(H - H0) / (abs(H_star) + 1e-30),
                    "E_I": float(np.linalg.norm(I - I0) / (I_star + 1e-30)),
                    "E_J": float(np.linalg.norm(J - J0) / (J_star + 1e-30)),
                    **sh,
                    "length": polygon_length(pts),
                }
            )
    return {
        "label": label,
        "model": "REGULARISED_FILAMENT_EVOLUTION_DYN_A",
        "not": "FULL_3D_EULER_CERTIFIED",
        "delta": delta,
        "delta_mode": "matched_delta_over_Thi_0.05",
        "tau_max": tau_max,
        "dtau": dtau,
        "geometry_hash0": sha256_array(pts0),
        "geometry_hash_final": sha256_array(pts),
        "samples": samples,
        "E_H_max": max(s["E_H"] for s in samples),
        "E_I_max": max(s["E_I"] for s in samples),
        "E_J_max": max(s["E_J"] for s in samples),
        "d_shape_final": samples[-1]["d_shape_SO3"],
    }


def run() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    r512 = resolve_r512_analytic()["points"]
    try:
        t300 = resolve_t300()["points"]
    except Exception as exc:  # noqa: BLE001
        t300 = None
        t300_err = str(exc)
    else:
        t300_err = None
    ring = circular_ring(64)["points"]

    trajectories = []
    for label, pts in (("R512", r512), ("RING", ring)):
        # downsample for budget
        if len(pts) > 128:
            idx = np.linspace(0, len(pts) - 1, 128, dtype=int)
            pts = pts[idx]
        for dtau in DT_TAU_LADDER:
            trajectories.append(evolve_trajectory(pts, label=f"{label}_dtau_{dtau}", tau_max=TAU_SMOKE, dtau=dtau))
        # one pilot at finest dtau
        trajectories.append(
            evolve_trajectory(pts, label=f"{label}_pilot", tau_max=min(TAU_PILOT, 0.25), dtau=DT_TAU_LADDER[-1])
        )

    if t300 is not None:
        idx = np.linspace(0, len(t300) - 1, 96, dtype=int)
        trajectories.append(
            evolve_trajectory(t300[idx], label="T300_smoke", tau_max=TAU_SMOKE, dtau=DT_TAU_LADDER[0])
        )
    else:
        trajectories.append({"label": "T300", "status": "BLOCKED", "reason": t300_err})

    out = {
        "phase": "F",
        "DYN_B": "UNRESOLVED",
        "trajectories": trajectories,
        "elapsed_s": time.perf_counter() - t0,
    }
    dump_json(OUTPUTS / "dynamics" / "DYN_A_baseline.json", out)
    return out


if __name__ == "__main__":
    print(run()["elapsed_s"])
