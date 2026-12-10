"""H05–H07: Hamiltonian energy, FD variation, impulse validations."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from ruban_research_v041.constants import (
    FD_ABS_DIMLESS_MAX,
    FD_H_OVER_L,
    FD_REL_ERR_MAX,
    GAMMA_NORM,
    RHO_F_NORM,
)
from ruban_research_v041.geometry.loaders import circular_ring, polygon_length, sample_polygon
from ruban_research_v041.hashutil import dump_json
from ruban_research_v041.hamiltonian.energy import (
    directional_variation_from_velocity,
    filament_hamiltonian_delta,
)
from ruban_research_v041.hamiltonian.impulses import (
    angular_impulse,
    kelvin_impulse,
    origin_shift_identity,
)
from ruban_research_v041.independent_audit.biot_savart_reference import polygon_bs_velocity
from ruban_research_v041.paths import OUTPUTS, ensure_out_dirs


def _vertex_velocities(pts: np.ndarray, delta: float) -> np.ndarray:
    # Evaluate at vertices with small offset along inward... use edge midpoints projected? 
    # For FD comparison use velocity at vertices via polygon BS at vertex positions
    # (singular if delta->0; delta fixed positive).
    return polygon_bs_velocity(pts, pts, delta, gamma=GAMMA_NORM)


def fd_directional_derivative(
    pts: np.ndarray,
    eta: np.ndarray,
    delta: float,
    h: float,
) -> float:
    return (
        filament_hamiltonian_delta(pts + h * eta, delta)
        - filament_hamiltonian_delta(pts - h * eta, delta)
    ) / (2.0 * h)


def run_hamiltonian_validation() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    pts = sample_polygon(128)
    L = polygon_length(pts)
    delta = 0.05 * L
    rng = np.random.default_rng(20261210)
    # Random normal-ish variation (remove mean translation)
    eta = rng.normal(size=pts.shape)
    eta -= eta.mean(axis=0, keepdims=True)
    # Approximate normals: subtract tangential projection per vertex using edge tangents
    edges = np.roll(pts, -1, axis=0) - pts
    t_hat = edges / np.linalg.norm(edges, axis=1)[:, None]
    eta = eta - np.sum(eta * t_hat, axis=1)[:, None] * t_hat

    vel = _vertex_velocities(pts, delta)
    d_var = directional_variation_from_velocity(pts, eta, vel, gamma=GAMMA_NORM, rho_f=RHO_F_NORM)
    fd_rows = []
    for h_over in FD_H_OVER_L:
        h = h_over * L
        d_fd = fd_directional_derivative(pts, eta, delta, h)
        rel = abs(d_fd - d_var) / (abs(d_var) + 1e-30)
        abs_dim = abs(d_fd - d_var) / (abs(filament_hamiltonian_delta(pts, delta)) / L + 1e-30)
        fd_rows.append(
            {
                "h_over_L": h_over,
                "h": h,
                "D_FD": d_fd,
                "D_var": d_var,
                "rel_err": rel,
                "abs_dimless_err": abs_dim,
            }
        )
    # Best (smallest h that is not drowned by roundoff): take median of mid ladder
    mid = fd_rows[1:4]
    best_rel = float(np.min([r["rel_err"] for r in mid]))
    fd_ok = best_rel <= FD_REL_ERR_MAX or any(r["abs_dimless_err"] <= FD_ABS_DIMLESS_MAX for r in mid)

    # Translation invariance of H
    shift = np.array([1.2, -0.7, 0.4])
    H0 = filament_hamiltonian_delta(pts, delta)
    H1 = filament_hamiltonian_delta(pts + shift, delta)
    trans_rel = abs(H1 - H0) / (abs(H0) + 1e-30)

    # Impulse checks
    I = kelvin_impulse(pts)
    J = angular_impulse(pts)
    origin = origin_shift_identity(pts, shift)
    ring = circular_ring(64)["points"]
    I_ring = kelvin_impulse(ring)

    # Scaling laws smoke
    s = 2.0
    Hs = filament_hamiltonian_delta(s * pts, s * delta)
    Is = kelvin_impulse(s * pts)
    Js = angular_impulse(s * pts)
    scale = {
        "H_ratio": Hs / H0 if H0 else None,
        "H_expected": s,
        "I_ratio": float(np.linalg.norm(Is) / (np.linalg.norm(I) + 1e-30)),
        "I_expected": s**2,
        "J_ratio": float(np.linalg.norm(Js) / (np.linalg.norm(J) + 1e-30)),
        "J_expected": s**3,
    }

    report = {
        "experiment_id": "H05_H06_H07",
        "model": "H_BS_ROSENHEAD",
        "delta": delta,
        "L": L,
        "Ng": len(pts),
        "energy": H0,
        "fd_ladder": fd_rows,
        "fd_best_rel_err_mid": best_rel,
        "fd_pass_proposed": fd_ok,
        "translation_invariance_rel": trans_rel,
        "kelvin_impulse": I.tolist(),
        "angular_impulse": J.tolist(),
        "origin_shift": origin,
        "ring_impulse": I_ring.tolist(),
        "ring_impulse_xy_dominant": bool(abs(I_ring[2]) < 1e-8 and float(np.linalg.norm(I_ring[:2])) > 0),
        "scaling": scale,
        "qualifications": {
            "H3_C": "Continuous identities recorded in DERIVATION.md; FD tests discrete proxy.",
            "H3_D": "Discrete energy uses GL edge-edge quadrature; gradient proxy via velocity formula.",
            "H3_F": "Discrete Hamiltonian flow consistency NOT certified in this smoke; trajectory uses BS velocity field.",
        },
        "elapsed_s": time.perf_counter() - t0,
    }
    out = OUTPUTS / "hamiltonian"
    dump_json(out / "functional_gradient_validation.json", {"fd_ladder": fd_rows, "pass": fd_ok})
    dump_json(out / "linear_impulse_validation.json", {"I": I.tolist(), "ring_I": I_ring.tolist(), "scaling": scale})
    dump_json(out / "angular_impulse_validation.json", {"J": J.tolist(), "origin_shift": origin})
    dump_json(out / "discrete_hamiltonian_consistency.json", report)
    return report


def main() -> None:
    r = run_hamiltonian_validation()
    print("fd_pass", r["fd_pass_proposed"], "best_rel", r["fd_best_rel_err_mid"])
    print("trans", r["translation_invariance_rel"], "origin", r["origin_shift"]["rel_err"])


if __name__ == "__main__":
    main()
