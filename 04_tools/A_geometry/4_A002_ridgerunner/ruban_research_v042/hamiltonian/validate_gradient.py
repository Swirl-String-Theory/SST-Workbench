"""Phase B: three independent Hamiltonian derivative routes + historical regression."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from ruban_research_v042.constants import (
    FD_ABS_DIMLESS_MAX,
    FD_H_OVER_L,
    FD_REL_ERR_MAX,
    GAMMA_NORM,
    GRADIENT_GL_ORDERS,
    HIST_DH_CORRECTED,
    HIST_DH_GL,
    HIST_DH_PROXY,
    RHO_F_NORM,
)
from ruban_research_v042.geometry.loaders import circular_ring, polygon_length, sample_polygon
from ruban_research_v042.hashutil import dump_json
from ruban_research_v042.hamiltonian.energy import (
    directional_from_vertex_gradient,
    edge_integrated_variation,
    filament_hamiltonian_delta,
    historical_midpoint_proxy_variation,
    vertex_hamiltonian_gradient,
)
from ruban_research_v042.independent_audit.biot_savart_reference import polygon_bs_velocity
from ruban_research_v042.paths import OUTPUTS, ensure_out_dirs


def _make_eta(pts: np.ndarray, seed: int = 20261210) -> np.ndarray:
    """Reproduce v0.4.0 N128 variation construction."""
    rng = np.random.default_rng(seed)
    eta = rng.normal(size=pts.shape)
    eta -= eta.mean(axis=0, keepdims=True)
    edges = np.roll(pts, -1, axis=0) - pts
    t_hat = edges / np.linalg.norm(edges, axis=1)[:, None]
    eta = eta - np.sum(eta * t_hat, axis=1)[:, None] * t_hat
    return eta


def historical_n128_regression() -> dict[str, Any]:
    pts = sample_polygon(128)
    L = polygon_length(pts)
    delta = 0.05 * L
    eta = _make_eta(pts, seed=20261210)
    vel = polygon_bs_velocity(pts, pts, delta, gamma=GAMMA_NORM)
    proxy = historical_midpoint_proxy_variation(pts, eta, vel)
    gl_rows = []
    for order in (2, 4, 8, 16):
        dh = edge_integrated_variation(pts, eta, delta, order=order)
        target = HIST_DH_GL.get(order)
        gl_rows.append(
            {
                "order": order,
                "DH": dh,
                "target": target,
                "abs_err_vs_hist": abs(dh - target) if target is not None else None,
            }
        )
    d_edge16 = gl_rows[-1]["DH"]
    # Route 2: PL vertex gradient · η
    grad_var = vertex_hamiltonian_gradient(pts, delta, order=16)
    d_grad = directional_from_vertex_gradient(grad_var, eta)
    # Route 3: directional FD of discrete energy (not required at machine precision)
    h = 1e-6 * L
    d_fd = (
        filament_hamiltonian_delta(pts + h * eta, delta, order=8)
        - filament_hamiltonian_delta(pts - h * eta, delta, order=8)
    ) / (2.0 * h)
    return {
        "Ng": 128,
        "L": L,
        "delta": delta,
        "proxy_DH": proxy,
        "proxy_target": HIST_DH_PROXY,
        "proxy_match": abs(proxy - HIST_DH_PROXY) <= 1e-6,
        "gl_ladder": gl_rows,
        "corrected_DH_order16": d_edge16,
        "corrected_target": HIST_DH_CORRECTED,
        "corrected_abs_err": abs(d_edge16 - HIST_DH_CORRECTED),
        "vertex_gradient_DH": d_grad,
        "vertex_vs_edge_rel": abs(d_grad - d_edge16) / (abs(d_edge16) + 1e-30),
        "energy_FD_directional_h1e-6": d_fd,
        "FD_vs_edge_rel": abs(d_fd - d_edge16) / (abs(d_edge16) + 1e-30),
        "edge_vs_corrected_hist_pass": abs(d_edge16 - HIST_DH_CORRECTED) <= 1e-10,
    }


def fd_suite_for_geometry(pts: np.ndarray, label: str) -> dict[str, Any]:
    L = polygon_length(pts)
    delta = 0.05 * L
    eta = _make_eta(pts)
    d_var = edge_integrated_variation(pts, eta, delta, order=8)
    H0 = filament_hamiltonian_delta(pts, delta, order=8)
    rows = []
    for h_over in (1e-3, 1e-4, 1e-5, 1e-6):
        h = h_over * L
        d_fd = (
            filament_hamiltonian_delta(pts + h * eta, delta, order=8)
            - filament_hamiltonian_delta(pts - h * eta, delta, order=8)
        ) / (2.0 * h)
        rel = abs(d_fd - d_var) / (abs(d_var) + 1e-30)
        abs_dim = abs(d_fd - d_var) / (abs(H0) / L + 1e-30)
        rows.append({"h_over_L": h_over, "D_FD": d_fd, "D_var": d_var, "rel_err": rel, "abs_dimless_err": abs_dim})
    mid = rows[1:3]
    best_rel = float(min(r["rel_err"] for r in mid))
    ok = best_rel <= FD_REL_ERR_MAX or any(r["abs_dimless_err"] <= FD_ABS_DIMLESS_MAX for r in mid)
    return {"label": label, "Ng": len(pts), "fd_ladder": rows, "best_rel_mid": best_rel, "pass": ok, "D_var": d_var}


def run() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    hist = historical_n128_regression()
    suite = [
        fd_suite_for_geometry(circular_ring(48)["points"], "RING_N48"),
        fd_suite_for_geometry(sample_polygon(64), "Ruban_N64"),
        fd_suite_for_geometry(sample_polygon(128), "Ruban_N128"),
    ]

    report = {
        "phase": "B",
        "routes": {
            "1_edge_integrated_variational": True,
            "2_vertex_gradient_dot_eta": True,
            "3_central_finite_differences": True,
            "note": "Energy quadrature order is an error-convergence study, not a third differentiation algorithm.",
        },
        "hamiltonian_gradient_regression": hist,
        "full_geometry_suite": suite,
        "h3d_promoted": all(s["pass"] for s in suite) and hist.get("edge_vs_corrected_hist_pass", False),
        "elapsed_s": time.perf_counter() - t0,
    }
    dump_json(OUTPUTS / "hamiltonian" / "hamiltonian_gradient_regression.json", hist)
    dump_json(OUTPUTS / "hamiltonian" / "edge_integrated_variation.json", {"suite": suite, "hist": hist})
    dump_json(OUTPUTS / "hamiltonian" / "full_vertex_gradient_validation.json", report)
    return report


def main() -> None:
    r = run()
    h = r["hamiltonian_gradient_regression"]
    print("proxy", h["proxy_DH"], "match", h["proxy_match"])
    print("corrected16", h["corrected_DH_order16"], "err", h["corrected_abs_err"], "pass", h["edge_vs_corrected_hist_pass"])
    print("vertex_vs_edge", h["vertex_vs_edge_rel"], "FD_vs_edge", h["FD_vs_edge_rel"])
    for s in r["full_geometry_suite"]:
        print(s["label"], "pass", s["pass"], "best_rel", s["best_rel_mid"])
    print("H3D_promoted", r["h3d_promoted"], "elapsed", r["elapsed_s"])


if __name__ == "__main__":
    main()
