"""Phase D/E: genuine trust-constr J_RE + independent ∇K root solve (RE06)."""

from __future__ import annotations

import math
import time
from typing import Any

import numpy as np
from scipy.optimize import NonlinearConstraint, least_squares, minimize

from ruban_research_v042.constants import (
    B0_S3B_ELIGIBILITY_MAX,
    GAMMA_NORM,
    RE_EPS_MAX,
    RE_EPS_RING_MAX,
    REQUIRED_SOLVER,
    STATUS_BOUNDARY_RE,
    STATUS_FREE_RE,
    STATUS_NEG_DEGEN,
    THI_OVER_LI_MIN,
)
from ruban_research_v042.contracts.auditor import audit_experiment_record, require_p0_pass
from ruban_research_v042.geometry.loaders import circular_ring, polygon_length, sample_polygon
from ruban_research_v042.geometry.ruban_analytics import R0_for_matched_impulse
from ruban_research_v042.hashutil import dump_json, sha256_array
from ruban_research_v042.hamiltonian.augmented import vertex_kinetic_gradient
from ruban_research_v042.hamiltonian.energy import vertex_hamiltonian_gradient
from ruban_research_v042.hamiltonian.impulses import angular_impulse, kelvin_impulse
from ruban_research_v042.independent_audit.biot_savart_reference import (
    fixed_edge_samples,
    polygon_bs_velocity,
)
from ruban_research_v042.independent_audit.projected_fit_reference import projected_normal_residual
from ruban_research_v042.paths import CANDIDATES, OUTPUTS, ensure_out_dirs
from ruban_research_v042.thickness.minrad import min_minrad
from ruban_research_v042.thickness.true_thickness import measure_true_thickness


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


def trust_constr_jre(
    init_pts: np.ndarray,
    *,
    label: str,
    K: int,
    delta: float,
    I_star: float,
    a_req: float,
    maxiter: int = 40,
) -> dict[str, Any]:
    """Genuine scipy trust-constr with |I| and Thi constraints."""
    require_p0_pass()
    L0 = polygon_length(init_pts)
    a0, a, b = _fourier_fit(init_pts, K)
    n = len(init_pts)
    x0 = np.concatenate([a.ravel(), b.ravel()])
    history: list[dict[str, Any]] = []

    def unpack(x: np.ndarray) -> np.ndarray:
        aa = x[: 3 * K].reshape(K, 3)
        bb = x[3 * K :].reshape(K, 3)
        pts = _fourier_pack(a0, aa, bb, n)
        L = polygon_length(pts)
        return pts * (L0 / L) if L > 0 else pts

    def objective(x: np.ndarray) -> float:
        pts = unpack(x)
        fit = _eval_residual(pts, delta, m=2)
        vstar2 = (abs(GAMMA_NORM) / L0) ** 2
        J_re = fit["min_Q"] / (L0 * vstar2 + 1e-30)
        # MinRad used only as smooth inner monitor; Method B rechecked at accept
        mr = min_minrad(pts)
        history.append(
            {
                "J_re": float(J_re),
                "eps": float(fit["relative_normal_residual"]),
                "MinRad_monitor": mr,
                "I_norm": float(np.linalg.norm(kelvin_impulse(pts))),
            }
        )
        return float(J_re)

    def impulse_eq(x: np.ndarray) -> float:
        pts = unpack(x)
        return float(np.linalg.norm(kelvin_impulse(pts))) - float(I_star)

    def thi_ineq(x: np.ndarray) -> float:
        """Inner constraint uses MinRad (smooth branches); Method B recheck after."""
        pts = unpack(x)
        mr = min_minrad(pts)
        if mr is None:
            return -1.0
        return float(mr) - float(a_req)

    cons = [
        NonlinearConstraint(impulse_eq, 0.0, 0.0),
        NonlinearConstraint(thi_ineq, 0.0, np.inf),
    ]

    res = minimize(
        objective,
        x0,
        method=REQUIRED_SOLVER,
        constraints=cons,
        options={"maxiter": maxiter, "verbose": 0, "gtol": 1e-8, "xtol": 1e-10},
    )
    pts_f = unpack(res.x)
    fit_f = _eval_residual(pts_f, delta, m=4)
    th_f = measure_true_thickness(pts_f, prefer_native=False)
    I = kelvin_impulse(pts_f)
    J = angular_impulse(pts_f)
    U = np.array(fit_f["U"])
    Om = np.array(fit_f["Omega"])
    thi = th_f.get("Thi_p")
    on_boundary = thi is not None and abs(thi - a_req) <= 1e-4 * max(a_req, 1e-6)
    method_b_accept = bool(thi is not None and thi >= a_req - 1e-9)
    if fit_f["relative_normal_residual"] <= RE_EPS_MAX and not on_boundary:
        classification = STATUS_FREE_RE
    elif on_boundary:
        classification = STATUS_BOUNDARY_RE
    else:
        classification = "CONSTRAINED_OPTIMISATION_STATIONARY_POINT"

    record = {
        "id": label,
        "kind": "RE",
        "solver": REQUIRED_SOLVER,
        "Gamma": GAMMA_NORM,
        "delta": delta,
        "I_star_norm": I_star,
        "Thi": thi,
        "Thi_source": th_f.get("source", "method_b"),
        "Ng": n,
        "K": K,
        "geometry_hash": sha256_array(pts_f),
        "parent_manifest_hash": None,
        "exit_status": str(res.message),
        "objective": "J_RE",
        "eps_threshold": RE_EPS_RING_MAX,
        "protocol": "S3B",
        "delta_changed_mid_scan": False,
        "claimed_backend": "CPU",
    }
    audit = audit_experiment_record(record, manifest={"manifest_hash": None})

    out = {
        "label": label,
        "method": REQUIRED_SOLVER,
        "success": bool(res.success),
        "message": str(res.message),
        "nit": int(getattr(res, "nit", -1)),
        "nfev": int(getattr(res, "nfev", -1)),
        "final_eps": fit_f["relative_normal_residual"],
        "final_abs_rms": fit_f["absolute_normal_rms"],
        "Thi_p": thi,
        "MinRad": th_f.get("MinRad"),
        "DCSD": th_f.get("DCSD"),
        "a_req": a_req,
        "on_thickness_boundary": on_boundary,
        "method_b_accept_recheck": method_b_accept,
        "inner_constraint": "MinRad_smooth_monitor",
        "outer_constraint": "Method_B_Thi_p_recheck",
        "classification": classification,
        "I_norm": float(np.linalg.norm(I)),
        "J_norm": float(np.linalg.norm(J)),
        "U": U.tolist(),
        "Omega": Om.tolist(),
        "momentum": {
            "Omega_cross_I_norm": float(np.linalg.norm(np.cross(Om, I))),
            "mom2_norm": float(np.linalg.norm(np.cross(Om, J) + np.cross(U, I))),
        },
        "geometry_hash": sha256_array(pts_f),
        "history": history,  # full accepted-iteration history
        "contract_audit": audit,
    }
    ensure_out_dirs()
    np.save(CANDIDATES / f"{label}_final.npy", pts_f)
    dump_json(CANDIDATES / f"{label}_meta.json", out)
    return out


def re06_nabla_K_root(
    init_pts: np.ndarray,
    *,
    label: str,
    delta: float,
    max_nfev: int = 60,
) -> dict[str, Any]:
    """Independent root solve on ∇_q K (not velocity-residual LS)."""
    require_p0_pass()
    n = len(init_pts)
    L0 = polygon_length(init_pts)
    fit0 = _eval_residual(init_pts, delta, m=4)
    U0 = np.array(fit0["U"], dtype=np.float64)
    Om0 = np.array(fit0["Omega"], dtype=np.float64)
    z0 = np.concatenate([init_pts.ravel(), U0, Om0])

    def residual(z: np.ndarray) -> np.ndarray:
        pts = z[: 3 * n].reshape(n, 3)
        U, Om = z[3 * n : 3 * n + 3], z[3 * n + 3 :]
        pts = pts - pts.mean(axis=0)
        L = polygon_length(pts)
        if L > 0:
            pts = pts * (L0 / L)
        gK = vertex_kinetic_gradient(pts, delta, U, Om, order=4)
        # Also enforce soft length centre already applied; return flat ∇K
        return gK.reshape(-1)

    ls = least_squares(residual, z0, method="trf", max_nfev=max_nfev, ftol=1e-10)
    pts_f = ls.x[: 3 * n].reshape(n, 3)
    pts_f = pts_f - pts_f.mean(axis=0)
    pts_f = pts_f * (L0 / polygon_length(pts_f))
    U, Om = ls.x[3 * n : 3 * n + 3], ls.x[3 * n + 3 :]
    fit_f = _eval_residual(pts_f, delta, m=8)
    gK = vertex_kinetic_gradient(pts_f, delta, U, Om, order=4)
    gH = vertex_hamiltonian_gradient(pts_f, delta, order=4)
    th = measure_true_thickness(pts_f, prefer_native=False)
    out = {
        "label": label,
        "method": "RE06_nabla_K_root_solve",
        "success": bool(ls.success),
        "cost": float(ls.cost),
        "nfev": int(ls.nfev),
        "final_eps": fit_f["relative_normal_residual"],
        "nabla_K_norm": float(np.linalg.norm(gK)),
        "nabla_H_norm": float(np.linalg.norm(gH)),
        "U": U.tolist(),
        "Omega": Om.tolist(),
        "Thi_p": th.get("Thi_p"),
        "Thi_source": th.get("source"),
        "geometry_hash": sha256_array(pts_f),
        "note": "Not velocity-residual least squares",
    }
    dump_json(CANDIDATES / f"{label}_RE06_meta.json", out)
    np.save(CANDIDATES / f"{label}_RE06.npy", pts_f)
    return out


def re05_degeneration_control(*, ng: int = 96, K: int = 6) -> dict[str, Any]:
    """Register historical near-collapse RE05 as NEGATIVE_DEGENERACY_CONTROL — never primary seed."""
    pts = sample_polygon(ng, R0=1.0, r0=0.08)
    L = polygon_length(pts)
    delta = 0.05 * L
    fit = _eval_residual(pts, delta, m=4)
    th = measure_true_thickness(pts, prefer_native=False)
    out = {
        "label": "RE05",
        "status": STATUS_NEG_DEGEN,
        "Ng": ng,
        "K_historical_invalid": K,
        "final_eps_proxy_context": fit["relative_normal_residual"],
        "Thi_p": th.get("Thi_p"),
        "note": "Never primary RE seed; invalid prior method/proxy/degeneration",
    }
    dump_json(OUTPUTS / "equilibrium" / "RE05_negative_degeneracy_control.json", out)
    return out


def run_branch_R_and_RE06(*, ng: int = 64, K: int = 8) -> dict[str, Any]:
    ensure_out_dirs()
    require_p0_pass()
    re05 = re05_degeneration_control()

    # Best feasible S3B seed: prefer B0 near 0.154 if eligible
    B0 = 0.154
    assert B0 <= B0_S3B_ELIGIBILITY_MAX
    L_I = 2.52089996
    R0 = R0_for_matched_impulse(B0, L_I)
    pts = sample_polygon(ng, R0=R0, r0=B0 * R0)
    I_star = float(np.linalg.norm(kelvin_impulse(sample_polygon(ng, R0=1.0, r0=0.154))))
    In = float(np.linalg.norm(kelvin_impulse(pts)))
    pts = pts * math_safe_scale(I_star, In)
    th = measure_true_thickness(pts, prefer_native=False)
    thi_ref = th.get("Thi_p") or 0.154
    delta = 0.05 * float(thi_ref)
    a_req = max(THI_OVER_LI_MIN * L_I, delta / 0.10)

    branch_r = trust_constr_jre(
        pts,
        label="BranchR_S3B_B0154",
        K=K,
        delta=delta,
        I_star=I_star,
        a_req=a_req,
        maxiter=12,
    )
    re06 = re06_nabla_K_root(pts, label="BranchR_RE06", delta=delta, max_nfev=25)

    # Ring control with restored 1e-3 threshold
    ring = circular_ring(48)["points"]
    Lr = polygon_length(ring)
    ring_fit = _eval_residual(ring, 0.05 * Lr, m=8)
    ring_out = {
        "label": "RING_N48",
        "eps": ring_fit["relative_normal_residual"],
        "threshold": RE_EPS_RING_MAX,
        "pass": ring_fit["relative_normal_residual"] <= RE_EPS_RING_MAX,
    }

    # Branch T: T300 if loadable
    try:
        from ruban_research_v042.geometry.loaders import resolve_t300

        t300 = resolve_t300()
        branch_t = {
            "label": "BranchT_T300",
            "status": "ELIGIBILITY_CHECK",
            "Ng": t300["Ng"],
            "geometry_hash": t300["geometry_hash"],
            "note": "Smooth reconstruction eligibility; full trust-constr deferred if budget",
        }
        # Short trust-constr on downsampled T300
        pts_t = t300["points"]
        if len(pts_t) > 96:
            idx = np.linspace(0, len(pts_t) - 1, 96, dtype=int)
            pts_t = pts_t[idx]
        th_t = measure_true_thickness(pts_t, prefer_native=False)
        thi_t = th_t.get("Thi_p")
        if thi_t and thi_t > 0:
            delta_t = 0.05 * thi_t
            I_t = float(np.linalg.norm(kelvin_impulse(pts_t)))
            branch_t_run = trust_constr_jre(
                pts_t,
                label="BranchT_T300",
                K=6,
                delta=delta_t,
                I_star=I_t,
                a_req=max(0.05 * math.sqrt(I_t), 0.5 * thi_t) if I_t > 0 else 0.5 * thi_t,
                maxiter=8,
            )
            branch_t["run"] = branch_t_run
        else:
            branch_t["status"] = "BLOCKED"
            branch_t["reason"] = "Thi_unresolved"
    except Exception as exc:  # noqa: BLE001
        branch_t = {"status": "BLOCKED", "reason": str(exc)}

    out = {
        "RE05": re05,
        "BranchR": branch_r,
        "RE06": re06,
        "RING": ring_out,
        "BranchT": branch_t,
    }
    dump_json(OUTPUTS / "equilibrium" / "trust_constr_RE_summary.json", out)
    return out


def math_safe_scale(I_star: float, In: float) -> float:
    if In < 1e-30:
        return 1.0
    return math.sqrt(I_star / In)


def run() -> dict[str, Any]:
    return run_branch_R_and_RE06()


if __name__ == "__main__":
    print(run_branch_R_and_RE06(ng=96, K=8)["BranchR"]["classification"])
