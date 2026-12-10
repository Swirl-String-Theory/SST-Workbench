"""Corrected constraint-aware redistribution for v0.3.5 (does not alter v034)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ruban_research_v035.constants import (
    A_TARGET,
    NEAR_ACTIVE_REL,
    REDIST_ALPHA_LADDER,
    REDIST_MAX_DLEN_FRAC,
    REDIST_TRUST_ETA,
    TOL_FLOAT64_UNCERTAINTY,
    TOL_PRIMAL_FEAS_REL,
)


def edge_lengths(pts: np.ndarray) -> np.ndarray:
    p = np.asarray(pts, dtype=np.float64)
    return np.linalg.norm(np.roll(p, -1, axis=0) - p, axis=1)


def j_eq(pts: np.ndarray) -> float:
    """J_eq = (1/N) Σ (ell_i / ell_bar - 1)^2 = CV_ell^2."""
    ell = edge_lengths(pts)
    mean = float(np.mean(ell))
    if mean <= 0:
        return float("inf")
    return float(np.mean((ell / mean - 1.0) ** 2))


def j_eq_gradient_fd(pts: np.ndarray, h: float = 1e-7) -> np.ndarray:
    p = np.asarray(pts, dtype=np.float64).copy()
    g = np.zeros_like(p)
    for i in range(len(p)):
        for c in range(3):
            p[i, c] += h
            fp = j_eq(p)
            p[i, c] -= 2 * h
            fm = j_eq(p)
            p[i, c] += h
            g[i, c] = (fp - fm) / (2 * h)
    return g


def verify_j_eq_cv_identity(pts: np.ndarray) -> dict[str, Any]:
    ell = edge_lengths(pts)
    mean = float(np.mean(ell))
    cv = float(np.std(ell, ddof=0) / mean) if mean else float("inf")
    je = j_eq(pts)
    return {"J_eq": je, "CV": cv, "CV_sq": cv * cv, "abs_err": abs(je - cv * cv)}


def corrected_trust_scale(direction: np.ndarray, trust: float) -> tuple[np.ndarray, dict[str, Any]]:
    """Scale only when peak exceeds trust; handle peak=0 and nonfinite."""
    d = np.asarray(direction, dtype=np.float64).copy()
    norms = np.linalg.norm(d, axis=1)
    if not np.all(np.isfinite(norms)):
        return np.zeros_like(d), {"status": "nonfinite", "scaled": False}
    peak = float(np.max(norms)) if norms.size else 0.0
    info = {"peak": peak, "trust": trust, "scaled": False}
    if peak <= 0.0:
        return np.zeros_like(d), {**info, "status": "zero_peak"}
    if peak > trust:
        d *= trust / peak
        info["scaled"] = True
        info["status"] = "scaled_down"
    else:
        info["status"] = "within_trust_unchanged"
    return d, info


def continuous_segment_safety_bound(
    before: np.ndarray, after: np.ndarray, *, samples: int = 8
) -> dict[str, Any]:
    """Conservative linear-deformation clearance sampling + inconclusive → UNRESOLVED.

    Not a topology certificate. Discrete snapshots / writhe alone do not certify.
    """
    try:
        from ruban_research_v034.full_thickness import critical_self_distance
    except Exception as exc:  # noqa: BLE001
        return {"status": "UNRESOLVED", "reason": f"thickness module unavailable: {exc}"}

    clearances = []
    for s in np.linspace(0.0, 1.0, samples):
        mid = before + float(s) * (after - before)
        rep = critical_self_distance(mid)
        v = rep.get("min_critical_distance")
        if v is None:
            return {"status": "UNRESOLVED", "reason": "inconclusive_clearance", "writhe_is_isotopy": False}
        clearances.append(float(v))
    c0 = clearances[0]
    if c0 <= 0:
        return {"status": "UNRESOLVED", "reason": "nonpositive_initial_clearance", "clearances": clearances}
    if min(clearances) < 0.5 * c0:
        return {"status": "FAIL", "reason": "clearance_dropped_over_half", "clearances": clearances, "writhe_is_isotopy": False}
    return {"status": "PASS_CONSERVATIVE_SAMPLE", "clearances": clearances, "topology_certified": False, "writhe_is_isotopy": False}


def safe_redistribute_corrected(pts: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    """Feasibility restore if needed, then corrected J_eq step with full near-active constraints."""
    from ruban_cert_v020.geometry import edge_stats, total_length
    from ruban_research_v030.fractional_kkt import fractional_strut_gradient_full, length_gradient
    from ruban_research_v034.feasibility import scale_to_lower_bound, thickness_lower_bound
    from ruban_research_v034.full_thickness import active_contacts, method_b_thickness
    from ruban_research_v034.minrad import detect_active_minrad, minrad_gradient_analytical

    current = np.asarray(pts, dtype=np.float64).copy()
    info: dict[str, Any] = {
        "implementation": "v035_corrected",
        "v034_unmodified": True,
        "j_eq_identity": verify_j_eq_cv_identity(current),
    }
    parent_thick = method_b_thickness(current)
    lower = thickness_lower_bound(parent_thick)
    info["parent_Thi_full"] = parent_thick.get("Thi_full")
    if lower is not None and lower < A_TARGET * (1.0 - TOL_PRIMAL_FEAS_REL):
        current, factor = scale_to_lower_bound(current, lower)
        info["feasibility_restored"] = True
        info["restore_scale"] = factor
        info["note"] = "Feasibility restoration distinguished from feasibility-preserving redistribution."
    else:
        info["feasibility_restored"] = False

    # Desired direction: negative J_eq gradient (equidistribution)
    gJ = j_eq_gradient_fd(current)
    info["j_eq_grad_norm"] = float(np.linalg.norm(gJ))
    direction = -gJ
    edges = edge_stats(current)
    mean_edge = float(edges["ell_mean"])
    trust = REDIST_TRUST_ETA * mean_edge
    direction, tinfo = corrected_trust_scale(direction, trust)
    info["trust"] = tinfo

    # Full relevant constraints: no fixed 48/24 truncation.
    found = active_contacts(current, cutoff=2.0 * A_TARGET * (1.0 + NEAR_ACTIVE_REL), max_contacts=100000)
    struts = list(found.get("struts", []))
    kinks = detect_active_minrad(current, a_target=A_TARGET, eps_active=NEAR_ACTIVE_REL * A_TARGET)
    rows = []
    rhs = []
    scale = 2.0 * A_TARGET
    for s in struts:
        jac = fractional_strut_gradient_full(
            current, int(s["lead_vert_a"]), float(s["s"]), int(s["lead_vert_b"]), float(s["t"])
        ).reshape(-1)
        gap = float(s["length"]) - scale
        rows.append(jac)
        rhs.append(-gap - TOL_PRIMAL_FEAS_REL * scale)
    for k in kinks:
        jac = minrad_gradient_analytical(current, int(k["vertex"]), k["branch"]).reshape(-1)
        gap = float(k["mr"]) - A_TARGET
        rows.append(jac)
        rhs.append(-gap - TOL_PRIMAL_FEAS_REL * A_TARGET)
    info["n_constraints"] = len(rows)
    info["n_struts"] = len(struts)
    info["n_kinks"] = len(kinks)
    info["constraint_truncation"] = False

    flat_des = direction.reshape(-1)
    grad_l = length_gradient(current).reshape(-1)
    max_dL = REDIST_MAX_DLEN_FRAC * total_length(current)

    if rows:
        jac = np.vstack(rows)
        rhs_a = np.asarray(rhs, dtype=np.float64)
        from scipy.optimize import minimize

        # Trust region inside the QP: |ΔX_i| <= trust
        n = len(current)

        def objective(dflat: np.ndarray) -> float:
            # linear model of J_eq + proximal term
            return float(np.dot(gJ.reshape(-1), dflat) + 0.5 / max(trust, 1e-12) * np.dot(dflat, dflat))

        cons = [
            {"type": "ineq", "fun": lambda d, row=row, limit=limit: float(row @ d - limit)}
            for row, limit in zip(jac, rhs_a)
        ]
        cons.append({"type": "ineq", "fun": lambda d: float(max_dL - grad_l @ d)})

        # Per-vertex trust via infinity constraints on blocks is expensive; use peak L2 soft via barrier on peak.
        def trust_con(dflat: np.ndarray) -> float:
            d = dflat.reshape(n, 3)
            peak = float(np.max(np.linalg.norm(d, axis=1)))
            return float(trust - peak)

        cons.append({"type": "ineq", "fun": trust_con})
        d0 = flat_des.copy()
        peak0 = float(np.max(np.linalg.norm(d0.reshape(n, 3), axis=1)))
        if peak0 > trust and peak0 > 0:
            d0 *= trust / peak0
        result = minimize(objective, d0, method="SLSQP", constraints=cons, options={"maxiter": 120, "ftol": 1e-12, "disp": False})
        step = result.x.reshape(current.shape) if result.success else np.zeros_like(current)
        info["qp_status"] = "solved" if result.success else f"qp_failed:{result.message}"
    else:
        step = direction
        info["qp_status"] = "no_nearby_constraints"

    trials = []
    for alpha in REDIST_ALPHA_LADDER:
        candidate = current + float(alpha) * step
        # Nonlinear re-eval
        thick0 = method_b_thickness(current).get("Thi_full")
        thick1 = method_b_thickness(candidate).get("Thi_full")
        reasons = []
        length0 = total_length(current)
        length1 = total_length(candidate)
        rel = (length1 - length0) / length0 if length0 else float("inf")
        if rel > REDIST_MAX_DLEN_FRAC:
            reasons.append("length increase exceeds REDIST_MAX_DLEN_FRAC")
        move = float(np.max(np.linalg.norm(candidate - current, axis=1)))
        if move > trust * (1.0 + 1e-8):
            reasons.append("vertex step leaves the trust region")
        if thick0 is None or thick1 is None:
            reasons.append("nonlinear thickness re-evaluation incomplete")
        else:
            floor = float(thick0) * (1.0 - TOL_PRIMAL_FEAS_REL)
            if float(thick1) + TOL_FLOAT64_UNCERTAINTY < floor:
                reasons.append("nonlinear thickness fell below parent by more than TOL_PRIMAL_FEAS_REL")
            if float(thick1) + TOL_FLOAT64_UNCERTAINTY < A_TARGET:
                reasons.append("nonlinear thickness below a_target; not accepted as nearly feasible")
        safety = continuous_segment_safety_bound(current, candidate)
        if safety.get("status") == "FAIL":
            reasons.append("continuous_safety_fail")
        elif safety.get("status") == "UNRESOLVED":
            reasons.append("continuous_safety_unresolved")
        # Original-objective KKT required before acceptance — computed by caller if accepted.
        ok = not reasons
        edges_a = edge_stats(candidate)
        trials.append(
            {
                "alpha": float(alpha),
                "accepted": ok,
                "reasons": reasons,
                "Thi_after": thick1,
                "edge_ratio_after": edges_a["ell_ratio"],
                "edge_cv_after": edges_a["ell_cv"],
                "J_eq_after": j_eq(candidate),
                "max_vertex_move": move,
                "length_rel_change": rel,
                "continuous_safety": safety,
                "requires_original_objective_kkt": True,
            }
        )
        if ok:
            info.update({"accepted": True, "alpha": float(alpha), "trials": trials, **trials[-1]})
            return candidate, info
    info.update({"accepted": False, "alpha": None, "trials": trials, "rollback": True})
    return current, info
