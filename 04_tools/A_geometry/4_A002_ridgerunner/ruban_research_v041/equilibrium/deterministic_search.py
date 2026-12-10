"""Phase E: constrained J_RE minimisation + RE06 root solve (bounded)."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
from scipy.optimize import least_squares, minimize

from ruban_research_v041.constants import GAMMA_NORM, RE_EPS_MAX
from ruban_research_v041.geometry.loaders import circular_ring, polygon_length, sample_polygon
from ruban_research_v041.hashutil import dump_json, sha256_array
from ruban_research_v041.hamiltonian.energy import vertex_hamiltonian_gradient
from ruban_research_v041.hamiltonian.impulses import angular_impulse, kelvin_impulse
from ruban_research_v041.independent_audit.biot_savart_reference import (
    fixed_edge_samples,
    polygon_bs_velocity,
    polygonal_thickness_proxy,
)
from ruban_research_v041.independent_audit.projected_fit_reference import projected_normal_residual
from ruban_research_v041.paths import CANDIDATES, OUTPUTS, ensure_out_dirs


def _fourier_fit(pts: np.ndarray, K: int):
    n = len(pts)
    a0 = pts.mean(axis=0)
    a = np.zeros((K, 3))
    b = np.zeros((K, 3))
    sigma = 2 * np.pi * np.arange(n) / n
    for k in range(1, K + 1):
        a[k - 1] = 2.0 / n * np.sum(pts * np.cos(k * sigma)[:, None], axis=0)
        b[k - 1] = 2.0 / n * np.sum(pts * np.sin(k * sigma)[:, None], axis=0)
    return a0, a, b


def _fourier_pack(a0, a, b, n: int) -> np.ndarray:
    K = len(a)
    sigma = 2 * np.pi * np.arange(n) / n
    pts = np.repeat(a0.reshape(1, 3), n, axis=0)
    for k in range(1, K + 1):
        pts = pts + np.cos(k * sigma)[:, None] * a[k - 1] + np.sin(k * sigma)[:, None] * b[k - 1]
    return pts


def _eval_residual(pts: np.ndarray, delta: float, m: int = 4) -> dict[str, Any]:
    samples, weights, tangents = fixed_edge_samples(pts, m)
    vel = polygon_bs_velocity(pts, samples, delta, gamma=GAMMA_NORM)
    return projected_normal_residual(samples, vel, tangents, weights)


def jre_search(init_pts: np.ndarray, *, label: str, K: int, delta: float) -> dict[str, Any]:
    """Bounded SLSQP on Fourier coeffs; soft length penalty; report boundary activity."""
    L0 = polygon_length(init_pts)
    a0, a, b = _fourier_fit(init_pts, K)
    n = len(init_pts)
    x0 = np.concatenate([a.ravel(), b.ravel()])
    history: list[dict[str, float]] = []

    def unpack(x):
        aa = x[: 3 * K].reshape(K, 3)
        bb = x[3 * K :].reshape(K, 3)
        pts = _fourier_pack(a0, aa, bb, n)
        L = polygon_length(pts)
        return pts * (L0 / L) if L > 0 else pts

    def objective(x):
        pts = unpack(x)
        fit = _eval_residual(pts, delta, m=4)
        vstar2 = (abs(GAMMA_NORM) / L0) ** 2
        J_re = fit["min_Q"] / (L0 * vstar2 + 1e-30)
        history.append({"J_re": float(J_re), "eps": float(fit["relative_normal_residual"])})
        return float(J_re)

    res = minimize(objective, x0, method="L-BFGS-B", options={"maxiter": 25, "ftol": 1e-12})
    pts_f = unpack(res.x)
    fit_f = _eval_residual(pts_f, delta, m=8)
    I = kelvin_impulse(pts_f)
    J = angular_impulse(pts_f)
    U = np.array(fit_f["U"])
    Om = np.array(fit_f["Omega"])
    out = {
        "label": label,
        "method": "L-BFGS-B_J_RE",
        "note": "Unconstrained Fourier J_RE; momentum compatibility checked post hoc (not enforced as soft physical force).",
        "K": K,
        "success": bool(res.success),
        "message": str(res.message),
        "nit": int(getattr(res, "nit", -1)),
        "final_eps": fit_f["relative_normal_residual"],
        "final_abs_rms": fit_f["absolute_normal_rms"],
        "Thi_proxy": polygonal_thickness_proxy(pts_f),
        "classification": (
            "FREE_RELATIVE_EQUILIBRIUM_CANDIDATE"
            if fit_f["relative_normal_residual"] <= RE_EPS_MAX
            else "CONSTRAINED_OPTIMISATION_STATIONARY_POINT"
        ),
        "momentum": {
            "Omega_cross_I_norm": float(np.linalg.norm(np.cross(Om, I))),
            "mom2_norm": float(np.linalg.norm(np.cross(Om, J) + np.cross(U, I))),
        },
        "geometry_hash": sha256_array(pts_f),
        "history_tail": history[-5:],
        "init_eps": history[0]["eps"] if history else None,
    }
    ensure_out_dirs()
    np.save(CANDIDATES / f"{label}_final.npy", pts_f)
    dump_json(CANDIDATES / f"{label}_meta.json", out)
    return out


def re06_root_solve(init_pts: np.ndarray, *, label: str, delta: float) -> dict[str, Any]:
    n = len(init_pts)
    L0 = polygon_length(init_pts)
    fit0 = _eval_residual(init_pts, delta, m=4)
    z0 = np.concatenate([init_pts.ravel(), np.array(fit0["U"]), np.array(fit0["Omega"])])

    def residual(z):
        pts = z[: 3 * n].reshape(n, 3)
        U, Om = z[3 * n : 3 * n + 3], z[3 * n + 3 :]
        pts = pts - pts.mean(axis=0)
        pts = pts * (L0 / polygon_length(pts))
        samples, weights, tangents = fixed_edge_samples(pts, 4)
        vel = polygon_bs_velocity(pts, samples, delta, gamma=GAMMA_NORM)
        Xc = np.average(samples, axis=0, weights=weights)
        r = samples - Xc
        chunks = []
        for i in range(len(samples)):
            t = tangents[i] / (np.linalg.norm(tangents[i]) + 1e-30)
            P = np.eye(3) - np.outer(t, t)
            chunks.append(np.sqrt(weights[i]) * (P @ (vel[i] - U - np.cross(Om, r[i]))))
        return np.concatenate(chunks)

    ls = least_squares(residual, z0, method="trf", max_nfev=40, ftol=1e-10)
    pts_f = ls.x[: 3 * n].reshape(n, 3)
    pts_f = pts_f - pts_f.mean(axis=0)
    pts_f = pts_f * (L0 / polygon_length(pts_f))
    U, Om = ls.x[3 * n : 3 * n + 3], ls.x[3 * n + 3 :]
    fit_f = _eval_residual(pts_f, delta, m=8)
    grad = vertex_hamiltonian_gradient(pts_f, delta, order=4).reshape(-1)
    out = {
        "label": label,
        "method": "RE06_least_squares_root",
        "success": bool(ls.success),
        "cost": float(ls.cost),
        "nfev": int(ls.nfev),
        "final_eps": fit_f["relative_normal_residual"],
        "grad_norm": float(np.linalg.norm(grad)),
        "U": U.tolist(),
        "Omega": Om.tolist(),
        "geometry_hash": sha256_array(pts_f),
        "classification": (
            "FREE_RELATIVE_EQUILIBRIUM_CANDIDATE"
            if fit_f["relative_normal_residual"] <= RE_EPS_MAX
            else "CONSTRAINED_OPTIMISATION_STATIONARY_POINT"
        ),
    }
    np.save(CANDIDATES / f"{label}_RE06.npy", pts_f)
    dump_json(CANDIDATES / f"{label}_RE06_meta.json", out)
    return out


def run() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    ruban = sample_polygon(96, r0=0.154)
    b008 = sample_polygon(96, r0=0.08)
    L = polygon_length(ruban)
    delta = 0.05 * L
    b008 = b008 * (L / polygon_length(b008))
    ring = circular_ring(48)["points"]
    fit_ring = _eval_residual(ring, 0.05 * polygon_length(ring), m=8)

    re05 = jre_search(b008, label="RE05_from_B0_0p08", K=6, delta=delta)
    re_r = jre_search(ruban, label="RE05b_from_R0154", K=6, delta=delta)
    re06 = re06_root_solve(ruban, label="RE06_R0154", delta=delta)

    report = {
        "phase": "E",
        "RE00_RING_eps": fit_ring["relative_normal_residual"],
        "RE05": re05,
        "RE05b": re_r,
        "RE06": re06,
        "elapsed_s": time.perf_counter() - t0,
    }
    dump_json(OUTPUTS / "equilibrium" / "deterministic_equilibrium_search.json", report)
    dump_json(OUTPUTS / "equilibrium" / "augmented_hamiltonian_root_search.json", re06)
    dump_json(
        OUTPUTS / "equilibrium" / "equilibrium_candidate_registry.json",
        {"candidates": [re05, re_r, re06], "ring_eps": fit_ring["relative_normal_residual"]},
    )
    return report


def main() -> None:
    r = run()
    print("RING", r["RE00_RING_eps"])
    for k in ("RE05", "RE05b", "RE06"):
        x = r[k]
        print(k, "eps", x.get("final_eps"), x.get("classification"), "init", x.get("init_eps"))


if __name__ == "__main__":
    main()
