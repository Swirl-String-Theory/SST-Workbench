"""H6-BASELINE: regularised filament evolution (RK4), conservation diagnostics."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from ruban_research_v040.constants import GAMMA_NORM, TAU_PILOT, TAU_SMOKE
from ruban_research_v040.geometry.loaders import circular_ring, polygon_length, resolve_r512_analytic, resolve_t300
from ruban_research_v040.hashutil import dump_json, sha256_array
from ruban_research_v040.hamiltonian.energy import filament_hamiltonian_delta
from ruban_research_v040.hamiltonian.impulses import angular_impulse, kelvin_impulse
from ruban_research_v040.independent_audit.biot_savart_reference import polygon_bs_velocity
from ruban_research_v040.paths import OUTPUTS, ensure_out_dirs


def _L_star(pts: np.ndarray) -> float:
    return polygon_length(pts)


def rhs(pts: np.ndarray, delta: float) -> np.ndarray:
    """Vertex velocity from regularised BS (no artificial damping)."""
    return polygon_bs_velocity(pts, pts, delta, gamma=GAMMA_NORM)


def rk4_step(pts: np.ndarray, delta: float, dt: float) -> np.ndarray:
    k1 = rhs(pts, delta)
    k2 = rhs(pts + 0.5 * dt * k1, delta)
    k3 = rhs(pts + 0.5 * dt * k2, delta)
    k4 = rhs(pts + dt * k3, delta)
    return pts + (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)


def shape_error(pts: np.ndarray, pts0: np.ndarray, L_star: float) -> float:
    """Crude co-moving error: best cyclic shift + translation (no rotation search)."""
    n = len(pts)
    best = 1e300
    c = pts.mean(axis=0)
    c0 = pts0.mean(axis=0)
    a = pts - c
    b0 = pts0 - c0
    for shift in range(0, n, max(1, n // 32)):
        b = np.roll(b0, shift, axis=0)
        err = float(np.sqrt(np.mean(np.sum((a - b) ** 2, axis=1))))
        best = min(best, err)
    return best / L_star


def evolve_trajectory(
    pts0: np.ndarray,
    *,
    label: str,
    tau_max: float,
    dtau: float,
) -> dict[str, Any]:
    L0 = _L_star(pts0)
    L_star = L0  # fixed initial reference scale
    v_star = abs(GAMMA_NORM) / L_star
    t_star = L_star**2 / abs(GAMMA_NORM)
    delta = 0.05 * L0
    H_star = abs(GAMMA_NORM) ** 2 * L_star  # rho_f=1
    I_star = abs(GAMMA_NORM) * L_star**2
    J_star = abs(GAMMA_NORM) * L_star**3

    pts = pts0.copy()
    H0 = filament_hamiltonian_delta(pts, delta)
    I0 = kelvin_impulse(pts)
    J0 = angular_impulse(pts)
    geom0 = sha256_array(pts)

    n_steps = max(1, int(round(tau_max / dtau)))
    dt = dtau * t_star
    samples = []
    # Record invariants at start, mid, end only (full H_δ is O(Ng²) quadrature).
    record_steps = {0, n_steps // 2, n_steps}
    for step in range(n_steps + 1):
        tau = step * dtau
        if step > 0:
            pts = rk4_step(pts, delta, dt)
        if step in record_steps:
            H = filament_hamiltonian_delta(pts, delta)
            I = kelvin_impulse(pts)
            J = angular_impulse(pts)
            samples.append(
                {
                    "step": step,
                    "tau": tau,
                    "E_H": abs(H - H0) / (abs(H_star) + 1e-30),
                    "E_I": float(np.linalg.norm(I - I0) / (I_star + 1e-30)),
                    "E_J": float(np.linalg.norm(J - J0) / (J_star + 1e-30)),
                    "d_shape": shape_error(pts, pts0, L_star),
                    "length": polygon_length(pts),
                }
            )
    return {
        "label": label,
        "model": "REGULARISED_FILAMENT_EVOLUTION",
        "not": "FULL_3D_EULER_CERTIFIED",
        "Ng": len(pts0),
        "geometry_hash_initial": geom0,
        "geometry_hash_final": sha256_array(pts),
        "L_star": L_star,
        "v_star": v_star,
        "t_star": t_star,
        "delta": delta,
        "tau_max": tau_max,
        "dtau": dtau,
        "n_steps": n_steps,
        "samples": samples,
        "final": samples[-1],
        "integrator": "RK4_not_symplectic",
    }


def run_baselines() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    trajs = []
    # Smoke then pilot for primary geometries
    configs = [
        ("RING", circular_ring(64)["points"], TAU_SMOKE, 5e-3),
        ("R512", resolve_r512_analytic()["points"][::4], TAU_SMOKE, 5e-3),  # Ng=128 subsample for budget
        ("T300", resolve_t300()["points"][::2], TAU_SMOKE, 5e-3),  # Ng~150
    ]
    for label, pts, tau, dtau in configs:
        trajs.append(evolve_trajectory(pts, label=f"{label}_smoke", tau_max=tau, dtau=dtau))
    # Pilot for ring only (cheap control)
    trajs.append(evolve_trajectory(circular_ring(64)["points"], label="RING_pilot", tau_max=TAU_PILOT, dtau=5e-3))

    report = {
        "experiment_id": "H12-BASELINE",
        "trajectories": trajs,
        "elapsed_s": time.perf_counter() - t0,
    }
    dump_json(OUTPUTS / "dynamics" / "trajectory_registry.json", report)
    dump_json(
        OUTPUTS / "dynamics" / "invariant_conservation.json",
        {"trajectories": [{k: t[k] for k in ("label", "final", "tau_max", "dtau")} for t in trajs]},
    )
    return report


def main() -> None:
    r = run_baselines()
    for t in r["trajectories"]:
        f = t["final"]
        print(t["label"], "EH", f["E_H"], "EI", f["E_I"], "EJ", f["E_J"], "shape", f["d_shape"])


if __name__ == "__main__":
    main()
