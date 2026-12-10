"""Direct projected, arc-length-weighted rigid-motion fit (SVD)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ruban_cert_v020.normal_residual import edge_weights, project_normal, unit_tangents


def _rigid_jacobian(x: np.ndarray) -> np.ndarray:
    """Columns are d/dU and d/dΩ of U + Ω × x."""
    m = np.zeros((3, 6), dtype=np.float64)
    m[:, 0:3] = np.eye(3)
    m[0, 4] = x[2]
    m[0, 5] = -x[1]
    m[1, 3] = -x[2]
    m[1, 5] = x[0]
    m[2, 3] = x[1]
    m[2, 4] = -x[0]
    return m


def projected_normal_fit(pts: np.ndarray, vel: np.ndarray) -> dict[str, Any]:
    """Minimise Q(U, Ω) = Σ w_i ||P_⊥(v_i - U - Ω×(X_i-X_c))||^2 by SVD.

    A zero normal-velocity denominator or a rank-deficient design is reported
    explicitly. epsilon_perp is not replaced by zero in those cases.
    """
    pts = np.asarray(pts, dtype=np.float64)
    vel = np.asarray(vel, dtype=np.float64)
    n = len(pts)
    if n < 3:
        raise ValueError("need >= 3 points")
    if vel.shape != pts.shape:
        raise ValueError("velocity shape must match points")

    xc = pts.mean(axis=0)
    x = pts - xc
    tangents = unit_tangents(pts)
    w = edge_weights(pts)
    rows = []
    rhs = []
    for i in range(n):
        ti = tangents[i]
        pmat = np.eye(3) - np.outer(ti, ti)
        jac = pmat @ _rigid_jacobian(x[i])
        sw = math.sqrt(max(float(w[i]), 0.0))
        rows.append(sw * jac)
        rhs.append(sw * (pmat @ vel[i]))
    design = np.vstack(rows)
    b = np.concatenate(rhs)
    _u, singular, vt = np.linalg.svd(design, full_matrices=False)
    smax = float(singular[0]) if len(singular) else 0.0
    tol = 1e-10 * smax if smax > 0.0 else 0.0
    rank = int(np.sum(singular > tol)) if smax > 0.0 else 0
    if smax <= 0.0 or rank == 0:
        coef = np.zeros(6, dtype=np.float64)
        rank_note = "design has no positive singular value"
    else:
        sinv = np.array([1.0 / s if s > tol else 0.0 for s in singular])
        coef = vt.T @ (sinv * (_u.T @ b))
        rank_note = "full column rank" if rank == 6 else "rank-deficient pseudoinverse"

    translation = coef[:3]
    omega = coef[3:]
    fit = np.empty_like(vel)
    for i in range(n):
        fit[i] = translation + np.cross(omega, x[i])
    resid = project_normal(vel - fit, tangents)
    v_n = project_normal(vel, tangents)
    num = float(np.sum(w * np.sum(resid * resid, axis=1)))
    den = float(np.sum(w * np.sum(v_n * v_n, axis=1)))
    rms = float(math.sqrt(num / max(float(np.sum(w)), 1e-30)))
    if den <= 1e-30:
        return {
            "epsilon_perp": None,
            "absolute_normal_rms": rms,
            "numerator": num,
            "denominator": den,
            "denominator_note": "degenerate normal-velocity denominator",
            "translation_U": translation.tolist(),
            "angular_rate_Omega": omega.tolist(),
            "singular_values": singular.tolist(),
            "numerical_rank": rank,
            "rank_deficient": True,
            "rank_note": rank_note,
            "method": "svd_projected_arclength_weighted_normal_fit",
        }
    return {
        "epsilon_perp": float(math.sqrt(num / den)),
        "absolute_normal_rms": rms,
        "numerator": num,
        "denominator": den,
        "denominator_note": "ok",
        "translation_U": translation.tolist(),
        "angular_rate_Omega": omega.tolist(),
        "singular_values": singular.tolist(),
        "numerical_rank": rank,
        "rank_deficient": bool(rank < 6),
        "rank_note": rank_note,
        "method": "svd_projected_arclength_weighted_normal_fit",
    }


def _circle(n: int = 48, radius: float = 1.0) -> np.ndarray:
    t = 2.0 * math.pi * np.arange(n) / n
    return np.column_stack((radius * np.cos(t), radius * np.sin(t), np.zeros(n)))


def _trefoil_sample(n: int = 48) -> np.ndarray:
    from ruban_cert_v020.geometry import ruban_trefoil

    return ruban_trefoil(n=n, r0=0.3)


def validate_projected_fit_cases(n: int = 48) -> dict[str, Any]:
    """Synthetic checks required before hydrodynamic comparisons."""
    pts = _trefoil_sample(n)
    xc = pts.mean(axis=0)
    x = pts - xc
    tangents = unit_tangents(pts)
    cases: list[dict[str, Any]] = []

    def add(name: str, curve: np.ndarray, vel: np.ndarray, expect: str) -> None:
        fit = projected_normal_fit(curve, vel)
        eps = fit["epsilon_perp"]
        cases.append(
            {
                "name": name,
                "expect": expect,
                "epsilon_perp": eps,
                "denominator_note": fit["denominator_note"],
                "numerical_rank": fit["numerical_rank"],
                "rank_deficient": fit["rank_deficient"],
                "absolute_normal_rms": fit["absolute_normal_rms"],
            }
        )

    add("pure_translation", pts, np.tile(np.array([0.2, -0.1, 0.05]), (len(pts), 1)), "epsilon~0")
    omega = np.array([0.1, -0.2, 0.3])
    add("pure_rotation", pts, np.cross(np.tile(omega, (len(pts), 1)), x), "epsilon~0")
    trans = np.array([0.05, 0.02, -0.01])
    add(
        "combined_rigid",
        pts,
        trans + np.cross(np.tile(omega, (len(pts), 1)), x),
        "epsilon~0",
    )
    add("pure_tangential", pts, tangents, "degenerate_denominator")
    normal = project_normal(np.tile(np.array([0.0, 0.0, 1.0]), (len(pts), 1)), tangents)
    sign = np.array([1.0 if i % 2 == 0 else -1.0 for i in range(len(pts))])[:, None]
    add("nonrigid_normal", pts, normal * sign, "epsilon_large")

    shift = n // 5
    cyc_pts = np.roll(pts, shift, axis=0)
    cyc_vel = np.roll(trans + np.cross(np.tile(omega, (len(pts), 1)), x), shift, axis=0)
    add("cyclic_relabel_rigid", cyc_pts, cyc_vel, "epsilon~0")

    rev = pts[::-1].copy()
    rev_vel = (trans + np.cross(np.tile(omega, (len(pts), 1)), x))[::-1].copy()
    add("reversed_orientation_rigid", rev, rev_vel, "epsilon~0")

    axis = np.array([1.0, 2.0, 3.0])
    axis = axis / np.linalg.norm(axis)
    ang = 0.7
    k = np.array(
        [
            [0.0, -axis[2], axis[1]],
            [axis[2], 0.0, -axis[0]],
            [-axis[1], axis[0], 0.0],
        ]
    )
    rot = np.eye(3) + math.sin(ang) * k + (1.0 - math.cos(ang)) * (k @ k)
    add(
        "global_coordinate_rotation",
        pts @ rot.T,
        (trans + np.cross(np.tile(omega, (len(pts), 1)), x)) @ rot.T,
        "epsilon~0",
    )
    add(
        "uniform_scaling_velocity_over_s",
        2.5 * pts,
        (trans + np.cross(np.tile(omega, (len(pts), 1)), x)) / 2.5,
        "epsilon~0",
    )

    # Unequal arclength: keep the same geometric samples but duplicate a
    # parameter cluster by interpolating extra points near one vertex.
    clustered = pts.copy()
    clustered[1] = 0.85 * pts[0] + 0.15 * pts[1]
    vel_c = trans + np.cross(np.tile(omega, (len(pts), 1)), clustered - clustered.mean(axis=0))
    add("unequal_arclength_rigid", clustered, vel_c, "epsilon~0")

    # Rank-deficient control: collinear samples, pure binormal velocity.
    line = np.column_stack((np.linspace(0, 1, n), np.zeros(n), np.zeros(n)))
    add("collinear_rank_control", line, np.tile(np.array([0.0, 0.0, 1.0]), (n, 1)), "rank_or_geometry")

    def ok_case(row: dict[str, Any]) -> bool:
        eps = row["epsilon_perp"]
        if row["expect"] == "epsilon~0":
            return eps is not None and eps <= 1e-8
        if row["expect"] == "degenerate_denominator":
            return eps is None and row["denominator_note"].startswith("degenerate")
        if row["expect"] == "epsilon_large":
            return eps is not None and eps >= 0.05
        if row["expect"] == "rank_or_geometry":
            return bool(row["rank_deficient"]) or eps is None or (eps is not None and eps > 1e-6)
        return False

    for row in cases:
        row["ok"] = bool(ok_case(row))
    return {
        "n": n,
        "cases": cases,
        "all_ok": all(c["ok"] for c in cases),
        "method": "svd_projected_arclength_weighted_normal_fit",
    }
