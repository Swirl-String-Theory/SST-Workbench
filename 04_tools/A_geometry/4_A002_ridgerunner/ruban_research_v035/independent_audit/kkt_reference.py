"""Independent KKT reference from mathematical definitions (SciPy NNLS)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ruban_research_v035.constants import A_TARGET, FD_STEP, TOL_GRAD_ABS, TOL_GRAD_REL


def length_gradient(pts: np.ndarray) -> np.ndarray:
    """∇L for closed polygon: unit incoming - unit outgoing at each vertex."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    prev = np.roll(p, 1, axis=0)
    nxt = np.roll(p, -1, axis=0)
    e_in = p - prev
    e_out = nxt - p
    u_in = e_in / np.linalg.norm(e_in, axis=1)[:, None]
    u_out = e_out / np.linalg.norm(e_out, axis=1)[:, None]
    return u_in - u_out


def fractional_strut_points(
    pts: np.ndarray, i: int, s: float, j: int, t: float
) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    pi = p[i]
    pi1 = p[(i + 1) % n]
    pj = p[j]
    pj1 = p[(j + 1) % n]
    P = (1.0 - s) * pi + s * pi1
    Q = (1.0 - t) * pj + t * pj1
    return P, Q


def fractional_strut_gradient(
    pts: np.ndarray, i: int, s: float, j: int, t: float
) -> np.ndarray:
    """Gradient of g = |P-Q| - 2a distributed over four vertices (independent of a)."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    P, Q = fractional_strut_points(p, i, s, j, t)
    d = P - Q
    dist = float(np.linalg.norm(d))
    if dist < 1e-30:
        return np.zeros((n, 3), dtype=np.float64)
    u = d / dist
    g = np.zeros((n, 3), dtype=np.float64)
    g[i] += (1.0 - s) * u
    g[(i + 1) % n] += s * u
    g[j] -= (1.0 - t) * u
    g[(j + 1) % n] -= t * u
    return g


def minrad_branches(pts: np.ndarray, i: int) -> dict[str, Any]:
    """R_i^± = ell_i^± / (2 tan(theta_i/2)) at vertex i."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    pm = p[(i - 1) % n]
    pi = p[i]
    pp = p[(i + 1) % n]
    e_m = pi - pm
    e_p = pp - pi
    ell_m = float(np.linalg.norm(e_m))
    ell_p = float(np.linalg.norm(e_p))
    if ell_m < 1e-30 or ell_p < 1e-30:
        return {"vertex": i, "theta": 0.0, "R_minus": math.inf, "R_plus": math.inf, "degenerate": True}
    u_m = e_m / ell_m
    u_p = e_p / ell_p
    cos_turn = float(np.clip(-np.dot(u_m, u_p), -1.0, 1.0))
    # Interior turning angle between -u_m and u_p
    theta = math.acos(cos_turn)
    if theta < 1e-14 or abs(math.pi - theta) < 1e-14:
        return {"vertex": i, "theta": theta, "R_minus": math.inf, "R_plus": math.inf, "degenerate": True}
    tan_half = math.tan(0.5 * theta)
    R_m = ell_m / (2.0 * tan_half)
    R_p = ell_p / (2.0 * tan_half)
    return {
        "vertex": i,
        "theta": theta,
        "ell_minus": ell_m,
        "ell_plus": ell_p,
        "R_minus": R_m,
        "R_plus": R_p,
        "degenerate": False,
    }


def minrad_gradient_analytical(pts: np.ndarray, i: int, branch: str) -> np.ndarray:
    """Central finite-difference validated analytical gradient of R_i^branch."""
    # Use complex-step-free central FD as primary independent definition when analytic
    # form is cumbersome; also return FD gradient as the reference used in NNLS.
    return minrad_gradient_fd(pts, i, branch)


def minrad_gradient_fd(pts: np.ndarray, i: int, branch: str, h: float = FD_STEP) -> np.ndarray:
    p = np.asarray(pts, dtype=np.float64).copy()
    n = len(p)
    key = "R_minus" if branch in ("minus", "R_minus", "-") else "R_plus"
    g = np.zeros((n, 3), dtype=np.float64)
    # Only vertices i-1, i, i+1 affect local MinRad.
    for v in ((i - 1) % n, i, (i + 1) % n):
        for c in range(3):
            p[v, c] += h
            rp = minrad_branches(p, i)[key]
            p[v, c] -= 2 * h
            rm = minrad_branches(p, i)[key]
            p[v, c] += h
            if math.isfinite(rp) and math.isfinite(rm):
                g[v, c] = (rp - rm) / (2.0 * h)
    return g


def verify_minrad_fd(pts: np.ndarray, i: int, branch: str) -> dict[str, Any]:
    g1 = minrad_gradient_fd(pts, i, branch, h=FD_STEP)
    g2 = minrad_gradient_fd(pts, i, branch, h=FD_STEP * 0.5)
    diff = float(np.linalg.norm(g1 - g2))
    nrm = float(np.linalg.norm(g1)) + 1e-30
    return {
        "rel_diff_halved_step": diff / nrm,
        "abs_diff": diff,
        "ok": diff <= max(TOL_GRAD_ABS, TOL_GRAD_REL * nrm),
    }


def nnls_chi(grad: np.ndarray, A: np.ndarray) -> dict[str, Any]:
    """chi = min_{λ>=0} |grad - A λ|_2 / |grad|_2 using SciPy NNLS."""
    g = np.asarray(grad, dtype=np.float64).reshape(-1)
    gnorm = float(np.linalg.norm(g))
    if A.size == 0 or A.shape[1] == 0:
        return {"chi": 1.0 if gnorm > 0 else 0.0, "lam": np.zeros(0), "residual_norm": gnorm, "gnorm": gnorm}
    try:
        from scipy.optimize import nnls
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("SciPy required for independent NNLS") from exc
    lam, _ = nnls(A, g)
    resid = g - A @ lam
    rnorm = float(np.linalg.norm(resid))
    chi = rnorm / gnorm if gnorm > 1e-30 else 0.0
    return {"chi": chi, "lam": lam, "residual_norm": rnorm, "gnorm": gnorm}


def build_strut_matrix(pts: np.ndarray, struts: list[dict[str, Any]]) -> tuple[np.ndarray, list[float]]:
    n = len(pts)
    cols = []
    gaps = []
    for s in struts:
        jac = fractional_strut_gradient(
            pts, int(s["lead_vert_a"]), float(s["s"]), int(s["lead_vert_b"]), float(s["t"])
        ).reshape(-1)
        cols.append(jac)
        P, Q = fractional_strut_points(
            pts, int(s["lead_vert_a"]), float(s["s"]), int(s["lead_vert_b"]), float(s["t"])
        )
        gaps.append(float(np.linalg.norm(P - Q) - 2.0 * A_TARGET))
    if not cols:
        return np.zeros((3 * n, 0)), []
    return np.column_stack(cols), gaps


def build_kink_matrix(
    pts: np.ndarray, kinks: list[dict[str, Any]], *, a_target: float = A_TARGET
) -> tuple[np.ndarray, list[float]]:
    n = len(pts)
    cols = []
    gaps = []
    for k in kinks:
        branch = k.get("branch", "minus")
        jac = minrad_gradient_fd(pts, int(k["vertex"]), branch).reshape(-1)
        cols.append(jac)
        info = minrad_branches(pts, int(k["vertex"]))
        key = "R_minus" if branch in ("minus", "R_minus", "-") else "R_plus"
        gaps.append(float(info[key]) - a_target)
    if not cols:
        return np.zeros((3 * n, 0)), []
    return np.column_stack(cols), gaps


def evaluate_kkt(
    pts: np.ndarray,
    struts: list[dict[str, Any]],
    kinks: list[dict[str, Any]] | None = None,
    *,
    include_kinks: bool = True,
) -> dict[str, Any]:
    grad = length_gradient(pts).reshape(-1)
    A_s, gaps_s = build_strut_matrix(pts, struts)
    strut_only = nnls_chi(grad, A_s)
    result: dict[str, Any] = {
        "n_vertices": len(pts),
        "n_struts": A_s.shape[1],
        "chi_strut_only": strut_only["chi"],
        "matrix_shape_strut": list(A_s.shape),
    }
    if include_kinks and kinks:
        A_k, gaps_k = build_kink_matrix(pts, kinks)
        A = np.hstack([A_s, A_k]) if A_s.shape[1] or A_k.shape[1] else np.zeros((grad.size, 0))
        full = nnls_chi(grad, A)
        result.update(
            {
                "n_kinks": A_k.shape[1],
                "chi_strut_kink": full["chi"],
                "matrix_shape": list(A.shape),
                "lam": full["lam"].tolist(),
            }
        )
    else:
        result["n_kinks"] = 0
        result["chi_strut_kink"] = strut_only["chi"]
        result["matrix_shape"] = list(A_s.shape)
    return result


def negative_controls(pts: np.ndarray, struts: list[dict[str, Any]], kinks: list[dict[str, Any]]) -> dict[str, Any]:
    """Reproduce historical methodological errors as isolated controls."""
    # Vertex-vertex substitution: snap s,t to 0/1
    vv = []
    for s in struts:
        vv.append(
            {
                **s,
                "s": 0.0 if float(s["s"]) < 0.5 else 1.0,
                "t": 0.0 if float(s["t"]) < 0.5 else 1.0,
            }
        )
    out = {
        "vertex_vertex_substitution": evaluate_kkt(pts, vv, kinks, include_kinks=True),
        "missing_kink_columns": evaluate_kkt(pts, struts, kinks, include_kinks=False),
        "empty_contacts": evaluate_kkt(pts, [], [], include_kinks=True),
    }
    return out
