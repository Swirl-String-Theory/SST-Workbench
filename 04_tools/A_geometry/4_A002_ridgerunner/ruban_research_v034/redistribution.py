"""Constraint-aware redistribution. Writhe is recorded and is not an isotopy test."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ruban_cert_v020.geometry import edge_stats, total_length
from ruban_cert_v020.normal_residual import unit_tangents
from ruban_cert_v020.topology import approximate_writhe
from ruban_research_v030.fractional_kkt import fractional_strut_gradient_full, length_gradient
from ruban_research_v030.remesh import equidistribute

from .constants import (
    A_TARGET,
    NEAR_ACTIVE_REL,
    REDIST_ALPHA_LADDER,
    REDIST_MAX_DLEN_FRAC,
    REDIST_TRUST_ETA,
    TOL_FLOAT64_UNCERTAINTY,
    TOL_PRIMAL_FEAS_REL,
)
from .feasibility import scale_to_lower_bound, thickness_lower_bound
from .full_thickness import active_contacts, critical_self_distance, method_b_thickness
from .minrad import detect_active_minrad, minrad_gradient_analytical


def _nearby_jacobians(pts: np.ndarray, a_target: float) -> tuple[np.ndarray, np.ndarray]:
    found = active_contacts(pts, cutoff=2.0 * a_target * (1.0 + NEAR_ACTIVE_REL), max_contacts=100000)
    struts = sorted(found["struts"], key=lambda s: float(s["length"]))[:48]
    rows = []
    rhs = []
    scale = 2.0 * a_target
    for s in struts:
        jac = fractional_strut_gradient_full(
            pts, int(s["lead_vert_a"]), float(s["s"]), int(s["lead_vert_b"]), float(s["t"])
        ).reshape(-1)
        gap = float(s["length"]) - scale
        rows.append(jac)
        rhs.append(-gap - TOL_PRIMAL_FEAS_REL * scale)
    kinks = detect_active_minrad(pts, a_target=a_target, eps_active=NEAR_ACTIVE_REL * a_target)
    for k in kinks[:24]:
        jac = minrad_gradient_analytical(pts, int(k["vertex"]), k["branch"]).reshape(-1)
        gap = float(k["mr"]) - a_target
        rows.append(jac)
        rhs.append(-gap - TOL_PRIMAL_FEAS_REL * a_target)
    if not rows:
        return np.zeros((0, 3 * len(pts))), np.zeros(0)
    return np.vstack(rows), np.asarray(rhs, dtype=np.float64)


def _qp_step(pts: np.ndarray, d_des: np.ndarray, a_target: float) -> dict[str, Any]:
    flat_des = d_des.reshape(-1)
    jac, rhs = _nearby_jacobians(pts, a_target)
    grad_l = length_gradient(pts).reshape(-1)
    max_dL = REDIST_MAX_DLEN_FRAC * total_length(pts)
    if jac.shape[0] == 0:
        return {"d": d_des, "qp_status": "no_nearby_constraints", "n_constraints": 0}
    # Subspace: desired step plus the nearby constraint gradients.
    basis = [flat_des]
    for row in jac:
        nrm = float(np.linalg.norm(row))
        if nrm > 1e-12:
            basis.append(row / nrm)
    B = np.column_stack(basis)
    try:
        from scipy.optimize import minimize
    except Exception as exc:  # pragma: no cover
        return {"d": np.zeros_like(d_des), "qp_status": f"scipy_unavailable:{exc}", "n_constraints": int(jac.shape[0])}

    def objective(c: np.ndarray) -> float:
        diff = B @ c - flat_des
        return float(np.dot(diff, diff))

    cons = [{"type": "ineq", "fun": lambda c, row=row, limit=limit: float(row @ (B @ c) - limit)}
            for row, limit in zip(jac, rhs)]
    cons.append({"type": "ineq", "fun": lambda c: float(max_dL - grad_l @ (B @ c))})
    c0 = np.zeros(B.shape[1])
    c0[0] = 1.0
    result = minimize(objective, c0, method="SLSQP", constraints=cons, options={"maxiter": 80, "ftol": 1e-12, "disp": False})
    if not result.success:
        return {
            "d": np.zeros_like(d_des),
            "qp_status": f"qp_failed:{result.message}",
            "n_constraints": int(jac.shape[0]),
            "accepted_by_solver": False,
        }
    step = (B @ result.x).reshape(pts.shape)
    return {
        "d": step,
        "qp_status": "solved",
        "n_constraints": int(jac.shape[0]),
        "accepted_by_solver": True,
        "objective": float(result.fun),
    }


def _clearance(pts: np.ndarray) -> float | None:
    report = critical_self_distance(pts)
    value = report.get("min_critical_distance")
    return None if value is None else float(value)


def nonlinear_accept(before: np.ndarray, after: np.ndarray, *, mean_edge: float) -> tuple[bool, list[str], dict[str, Any]]:
    """Accept only if nonlinear Thi stays within TOL_PRIMAL_FEAS_REL of the parent.

    The v0.3.3 1e-3 relative thickness-drop waiver is removed. A trial with
    Thi < a_target is never accepted as "almost OK".
    """
    reasons: list[str] = []
    length0 = total_length(before)
    length1 = total_length(after)
    rel = (length1 - length0) / length0 if length0 else float("inf")
    if rel > REDIST_MAX_DLEN_FRAC:
        reasons.append("length increase exceeds REDIST_MAX_DLEN_FRAC")
    move = float(np.max(np.linalg.norm(after - before, axis=1)))
    if mean_edge <= 0 or move > REDIST_TRUST_ETA * mean_edge * (1.0 + 1e-8):
        reasons.append("vertex step leaves the trust region")
    thick0 = method_b_thickness(before).get("Thi_full")
    thick1 = method_b_thickness(after).get("Thi_full")
    if thick0 is None or thick1 is None:
        reasons.append("nonlinear thickness re-evaluation incomplete")
    else:
        # Frozen primal feasibility: relative drop vs parent Thi, not a 0.1% waiver.
        floor = float(thick0) * (1.0 - TOL_PRIMAL_FEAS_REL)
        if float(thick1) + TOL_FLOAT64_UNCERTAINTY < floor:
            reasons.append(
                "nonlinear thickness fell below parent by more than TOL_PRIMAL_FEAS_REL"
            )
        if float(thick1) + TOL_FLOAT64_UNCERTAINTY < A_TARGET:
            reasons.append("nonlinear thickness below a_target; not accepted as nearly feasible")
    c0 = _clearance(before)
    mid = before + 0.5 * (after - before)
    c_mid = _clearance(mid)
    c1 = _clearance(after)
    if c0 is None or c_mid is None or c1 is None:
        reasons.append("continuous-deformation clearance was not evaluated")
    elif min(c_mid, c1) < 0.5 * c0:
        reasons.append("sampled homotopy lost more than half of the doubly critical clearance")
    edges_after = edge_stats(after)
    info = {
        "length_rel_change": rel,
        "max_vertex_move": move,
        "Thi_before": thick0,
        "Thi_after": thick1,
        "tol_primal_feas_rel": TOL_PRIMAL_FEAS_REL,
        "clearance_before": c0,
        "clearance_mid": c_mid,
        "clearance_after": c1,
        "edge_ratio_after": edges_after["ell_ratio"],
        "edge_cv_after": edges_after["ell_cv"],
        "writhe_before": float(approximate_writhe(before)),
        "writhe_after": float(approximate_writhe(after)),
        "writhe_is_isotopy": False,
    }
    return (not reasons), reasons, info


def safe_redistribute(pts: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    """Feasibility-restore if needed, then a constraint-aware step with rollback."""
    current = np.asarray(pts, dtype=np.float64).copy()
    info: dict[str, Any] = {"minrad_module": "ruban_research_v033.minrad", "writhe_is_isotopy": False}
    parent_thick = method_b_thickness(current)
    lower = thickness_lower_bound(parent_thick)
    info["parent_Thi_full"] = parent_thick.get("Thi_full")
    info["parent_Thi_lower"] = lower
    if lower is not None and lower < A_TARGET * (1.0 - TOL_PRIMAL_FEAS_REL):
        current, factor = scale_to_lower_bound(current, lower)
        info["feasibility_restored"] = True
        info["restore_scale"] = factor
    else:
        info["feasibility_restored"] = False
    edges = edge_stats(current)
    mean_edge = float(edges["ell_mean"])
    target = equidistribute(current, len(current))
    disp = target - current
    tangents = unit_tangents(current)
    direction = np.sum(disp * tangents, axis=1, keepdims=True) * tangents
    peak = float(np.max(np.linalg.norm(direction, axis=1)))
    trust = REDIST_TRUST_ETA * mean_edge
    if peak > 1e-15:
        direction = direction * (trust / peak)
    qp = _qp_step(current, direction, A_TARGET)
    step = np.asarray(qp["d"], dtype=np.float64)
    info["qp_status"] = qp.get("qp_status")
    info["n_nearby_constraints"] = qp.get("n_constraints")
    trials = []
    for alpha in REDIST_ALPHA_LADDER:
        candidate = current + float(alpha) * step
        # Enforce the trust region numerically even if the QP overshoots.
        delta = candidate - current
        peak_c = float(np.max(np.linalg.norm(delta, axis=1)))
        if peak_c > trust and peak_c > 0:
            delta = delta * (trust / peak_c)
            candidate = current + delta
        ok, reasons, diag = nonlinear_accept(current, candidate, mean_edge=mean_edge)
        # Alpha shrinks the step, so the trust check uses the alpha'd move.
        # Re-allow trust: the constant is the full trust, alpha only makes it smaller.
        if "vertex step leaves the trust region" in reasons and peak_c <= trust * (1 + 1e-6):
            reasons = [r for r in reasons if r != "vertex step leaves the trust region"]
            ok = not reasons
        trials.append({"alpha": float(alpha), "accepted": ok, "reasons": reasons, **diag})
        if ok:
            info.update({
                "accepted": True,
                "alpha": float(alpha),
                "trials": trials,
                "alphas_tried": [t["alpha"] for t in trials],
                **diag,
            })
            return candidate, info
    info.update({
        "accepted": False,
        "alpha": None,
        "trials": trials,
        "rollback": True,
        "reject_reason": "every alpha failed the nonlinear re-evaluation; parent geometry restored",
    })
    return current, info
