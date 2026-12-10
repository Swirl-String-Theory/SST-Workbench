"""H09–H11: Ring control, B0 family scan, bounded RE search."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from ruban_research_v042.constants import B0_SCAN, GAMMA_NORM, HIST_R0, RE_EPS_MAX
from ruban_research_v042.geometry.loaders import (
    circular_ring,
    polygon_length,
    resolve_r512_analytic,
    resolve_t300,
    ruban_curve,
    sample_polygon,
)
from ruban_research_v042.hashutil import dump_json, sha256_array
from ruban_research_v042.hamiltonian.impulses import angular_impulse, kelvin_impulse
from ruban_research_v042.independent_audit.biot_savart_reference import (
    fixed_edge_samples,
    polygon_bs_velocity,
)
from ruban_research_v042.independent_audit.projected_fit_reference import projected_normal_residual
from ruban_research_v042.paths import OUTPUTS, ensure_out_dirs


def residual_report(pts: np.ndarray, delta: float, *, m: int = 16) -> dict[str, Any]:
    samples, weights, tangents = fixed_edge_samples(pts, m)
    vel = np.zeros_like(samples)
    for i0 in range(0, len(samples), 512):
        i1 = min(len(samples), i0 + 512)
        vel[i0:i1] = polygon_bs_velocity(pts, samples[i0:i1], delta, gamma=GAMMA_NORM)
    fit = projected_normal_residual(samples, vel, tangents, weights)
    U = np.array(fit["U"])
    Om = np.array(fit["Omega"])
    I = kelvin_impulse(pts)
    J = angular_impulse(pts)
    mom = {
        "Omega_cross_I": np.cross(Om, I).tolist(),
        "Omega_cross_I_norm": float(np.linalg.norm(np.cross(Om, I))),
        "Omega_cross_J_plus_U_cross_I": (np.cross(Om, J) + np.cross(U, I)).tolist(),
        "mom2_norm": float(np.linalg.norm(np.cross(Om, J) + np.cross(U, I))),
    }
    return {
        "epsilon": fit["relative_normal_residual"],
        "absolute_normal_rms": fit["absolute_normal_rms"],
        "U": fit["U"],
        "Omega": fit["Omega"],
        "rank": fit["matrix_rank"],
        "geometry_hash": sha256_array(pts),
        "length": polygon_length(pts),
        "I": I.tolist(),
        "J": J.tolist(),
        "momentum": mom,
        "M": m,
        "delta": delta,
    }


def run_ring_control() -> dict[str, Any]:
    ring = circular_ring(256, radius=1.0)["points"]
    L = polygon_length(ring)
    delta = 0.05 * L
    rep = residual_report(ring, delta, m=16)
    # Perturbed ring
    rng = np.random.default_rng(42)
    pert = ring.copy()
    pert[:, 2] += 0.02 * np.sin(4 * np.linspace(0, 2 * np.pi, len(ring), endpoint=False))
    pert += 0.005 * rng.normal(size=pert.shape)
    rep_p = residual_report(pert, delta, m=16)
    return {
        "RE00_RING": {**rep, "pass_stationarity": rep["epsilon"] is not None and rep["epsilon"] <= RE_EPS_MAX},
        "RE01_RING_P": {
            **rep_p,
            "detectable_residual": rep_p["epsilon"] > rep["epsilon"] * 2 if rep["epsilon"] else True,
        },
    }


def run_b0_scan() -> dict[str, Any]:
    rows = []
    for b0 in B0_SCAN:
        pts = sample_polygon(256, R0=HIST_R0, r0=b0 * HIST_R0)
        # Fix length scale to primary Ruban length
        L_ref = polygon_length(sample_polygon(256))
        L = polygon_length(pts)
        pts = pts * (L_ref / L)
        delta = 0.05 * L_ref
        rep = residual_report(pts, delta, m=8)
        rows.append({"B0": b0, **rep})
    best = min(rows, key=lambda r: r["epsilon"] if r["epsilon"] == r["epsilon"] else 1e9)
    return {"rows": rows, "best_B0": best["B0"], "best_epsilon": best["epsilon"]}


def _fourier_parametrization(pts: np.ndarray, K: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return a0, a[1..K], b[1..K] for closed polygon via DFT of coordinates."""
    n = len(pts)
    a0 = pts.mean(axis=0)
    a = np.zeros((K, 3))
    b = np.zeros((K, 3))
    sigma = 2 * np.pi * np.arange(n) / n
    for k in range(1, K + 1):
        a[k - 1] = 2.0 / n * np.sum(pts * np.cos(k * sigma)[:, None], axis=0)
        b[k - 1] = 2.0 / n * np.sum(pts * np.sin(k * sigma)[:, None], axis=0)
    return a0, a, b


def _eval_fourier(a0, a, b, n: int) -> np.ndarray:
    K = len(a)
    sigma = 2 * np.pi * np.arange(n) / n
    pts = np.repeat(a0.reshape(1, 3), n, axis=0)
    for k in range(1, K + 1):
        pts = pts + np.cos(k * sigma)[:, None] * a[k - 1] + np.sin(k * sigma)[:, None] * b[k - 1]
    return pts


def bounded_unrestricted_search(init_pts: np.ndarray, *, label: str, K: int = 8, steps: int = 40) -> dict[str, Any]:
    """Gradient-free coordinate descent on Fourier coeffs minimising ε_⊥ with fixed length."""
    L_ref = polygon_length(init_pts)
    delta = 0.05 * L_ref
    a0, a, b = _fourier_parametrization(init_pts, K)
    n = len(init_pts)

    def pack():
        pts = _eval_fourier(a0, a, b, n)
        pts = pts * (L_ref / polygon_length(pts))
        return pts

    pts = pack()
    best = residual_report(pts, delta, m=4)
    history = [{"step": 0, "epsilon": best["epsilon"]}]
    step_size = 0.01 * L_ref / n
    rng = np.random.default_rng(7)
    for s in range(1, steps + 1):
        improved = False
        # Random Fourier coefficient perturbation (bounded)
        da = step_size * rng.normal(size=a.shape)
        db = step_size * rng.normal(size=b.shape)
        a_try, b_try = a + da, b + db
        pts_try = _eval_fourier(a0, a_try, b_try, n)
        pts_try = pts_try * (L_ref / polygon_length(pts_try))
        rep = residual_report(pts_try, delta, m=4)
        if rep["epsilon"] < best["epsilon"]:
            a, b = a_try, b_try
            best = rep
            improved = True
        history.append({"step": s, "epsilon": best["epsilon"], "improved": improved})
        if s % 10 == 0:
            step_size *= 0.7
    return {
        "label": label,
        "K": K,
        "steps": steps,
        "final": best,
        "history": history,
        "eligible_RE_candidate": best["epsilon"] <= RE_EPS_MAX,
        "c3_imposed": False,
    }


def run() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    ring = run_ring_control()
    scan = run_b0_scan()
    # Conditional unrestricted searches (prereqs: static residual validation done)
    ruban = resolve_r512_analytic()["points"]
    t05 = resolve_t300()["points"]
    # Match T05 length to Ruban for fair search init scale
    Lr = polygon_length(ruban)
    t05s = t05 * (Lr / polygon_length(t05))
    search_r = bounded_unrestricted_search(ruban, label="from_R512", K=8, steps=30)
    search_t = bounded_unrestricted_search(t05s, label="from_T300", K=8, steps=30)
    report = {
        "experiment_id": "H09_H10_H11",
        "ring_controls": ring,
        "b0_scan": scan,
        "unrestricted_searches": [search_r, search_t],
        "elapsed_s": time.perf_counter() - t0,
    }
    out = OUTPUTS / "equilibrium"
    dump_json(out / "equilibrium_candidate_registry.json", {"ring": ring, "b0_best": scan["best_B0"]})
    dump_json(out / "analytical_family_scan.json", scan)
    dump_json(out / "relative_equilibrium_search.json", report)
    return report


def main() -> None:
    r = run()
    print("RING eps", r["ring_controls"]["RE00_RING"]["epsilon"], "pass", r["ring_controls"]["RE00_RING"]["pass_stationarity"])
    print("RING-P eps", r["ring_controls"]["RE01_RING_P"]["epsilon"])
    print("best B0", r["b0_scan"]["best_B0"], "eps", r["b0_scan"]["best_epsilon"])
    for s in r["unrestricted_searches"]:
        print(s["label"], "final_eps", s["final"]["epsilon"], "eligible", s["eligible_RE_candidate"])


if __name__ == "__main__":
    main()
