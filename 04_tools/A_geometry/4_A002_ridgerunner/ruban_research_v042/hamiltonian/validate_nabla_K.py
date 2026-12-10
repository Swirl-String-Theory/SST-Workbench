"""Phase B: direct energy differentiation + ∇K validation (+ F02 regression)."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from ruban_research_v042.constants import GAMMA_NORM, HIST_DH_CORRECTED
from ruban_research_v042.geometry.loaders import sample_polygon
from ruban_research_v042.hashutil import dump_json
from ruban_research_v042.hamiltonian.augmented import (
    angular_impulse_jacobian,
    kelvin_impulse_jacobian,
    validate_nabla_K_fd,
    vertex_kinetic_gradient,
)
from ruban_research_v042.hamiltonian.energy import (
    edge_integrated_variation,
    filament_hamiltonian_delta,
    vertex_hamiltonian_gradient,
)
from ruban_research_v042.hamiltonian.impulses import angular_impulse, kelvin_impulse
from ruban_research_v042.independent_audit.biot_savart_reference import polygon_bs_velocity
from ruban_research_v042.paths import OUTPUTS, ensure_out_dirs


def independent_double_quadrature_dH(
    pts: np.ndarray,
    eta: np.ndarray,
    delta: float,
    *,
    order: int = 4,
) -> float:
    """Independent energy FD-free directional derivative via finite difference of H_δ.

    This route differentiates the energy functional directly (central FD on H),
    not via the production BS variation operator.
    """
    h = 1e-7
    Hp = filament_hamiltonian_delta(pts + h * eta, delta, order=order)
    Hm = filament_hamiltonian_delta(pts - h * eta, delta, order=order)
    return (Hp - Hm) / (2.0 * h)


def run() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    pts = sample_polygon(64, R0=1.0, r0=0.154)
    L = float(np.sum(np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)))
    delta = 0.05 * L
    rng = np.random.default_rng(20261210)
    eta = rng.normal(size=pts.shape)
    eta -= eta.mean(axis=0)

    # F02 / DH regression
    H = filament_hamiltonian_delta(pts, delta, order=8)
    dh_edge = edge_integrated_variation(pts, eta, delta, order=8)
    gH = vertex_hamiltonian_gradient(pts, delta, order=8)
    dh_vert = float(np.sum(gH * eta))
    dh_indep = independent_double_quadrature_dH(pts, eta, delta, order=4)

    # DI/DJ sanity: FD on impulses
    DI = kelvin_impulse_jacobian(pts)
    I0 = kelvin_impulse(pts)
    # directional: DI · η should match FD of I
    dI_anal = np.einsum("aib,ib->a", DI, eta)
    h = 1e-7
    dI_fd = (kelvin_impulse(pts + h * eta) - kelvin_impulse(pts - h * eta)) / (2 * h)

    U = np.array([0.0, 0.0, 0.1])
    Om = np.array([0.0, 0.05, 0.0])
    gK = vertex_kinetic_gradient(pts, delta, U, Om, order=4)
    fdK = validate_nabla_K_fd(pts, delta, U, Om, h=1e-6, order=4, max_vertices=6)

    out = {
        "phase": "B",
        "H_delta": H,
        "HIST_DH_CORRECTED": HIST_DH_CORRECTED,
        "DH_edge": dh_edge,
        "DH_vertex": dh_vert,
        "DH_independent_energy_FD": dh_indep,
        "DH_edge_vs_vertex_rel": abs(dh_edge - dh_vert) / (abs(dh_edge) + 1e-30),
        "DH_indep_vs_vertex_rel": abs(dh_indep - dh_vert) / (abs(dh_vert) + 1e-30),
        "DI_directional_rel_err": float(np.linalg.norm(dI_anal - dI_fd) / (np.linalg.norm(dI_fd) + 1e-30)),
        "nabla_K_norm": float(np.linalg.norm(gK)),
        "nabla_K_fd": fdK,
        "g_star_definition": "g_*=rho_f*|Gamma|*v_*",
        "elapsed_s": time.perf_counter() - t0,
    }
    dump_json(OUTPUTS / "hamiltonian" / "phase_b_nabla_K.json", out)
    dump_json(OUTPUTS / "hamiltonian" / "gradient_validation.json", out)
    return out


if __name__ == "__main__":
    print(run()["nabla_K_fd"])
