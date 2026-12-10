"""Fractional-edge independent KKT audit with explicit scale/sign conventions."""

from __future__ import annotations

from typing import Any

import numpy as np

from .constants import A_TARGET, FD_GRAD_ABS_TOL, FD_GRAD_REL_TOL, FD_STEP
from .struts import parse_struts_file_fractional, strut_endpoints


def length_gradient(pts: np.ndarray) -> np.ndarray:
    n = len(pts)
    g = np.zeros_like(pts)
    for i in range(n):
        prev = pts[(i - 1) % n]
        nxt = pts[(i + 1) % n]
        e_prev = pts[i] - prev
        e_next = nxt - pts[i]
        lp = np.linalg.norm(e_prev)
        ln = np.linalg.norm(e_next)
        if lp > 1e-15:
            g[i] += e_prev / lp
        if ln > 1e-15:
            g[i] -= e_next / ln
    return g


def fractional_strut_gradient_full(
    pts: np.ndarray,
    lead_a: int,
    s: float,
    lead_b: int,
    t: float,
) -> np.ndarray:
    """Gradient of g = ||P(s)-Q(t)|| - 2a  (full unit normal; factor 1)."""
    n = len(pts)
    g = np.zeros_like(pts)
    ia = int(lead_a) % n
    ib = int(lead_b) % n
    ja = (ia + 1) % n
    jb = (ib + 1) % n
    p = (1.0 - s) * pts[ia] + s * pts[ja]
    q = (1.0 - t) * pts[ib] + t * pts[jb]
    d = p - q
    dist = float(np.linalg.norm(d))
    if dist < 1e-15:
        return g
    nhat = d / dist
    g[ia] += (1.0 - s) * nhat
    g[ja] += s * nhat
    g[ib] -= (1.0 - t) * nhat
    g[jb] -= t * nhat
    return g


def fractional_strut_gradient_native_half(
    pts: np.ndarray,
    lead_a: int,
    s: float,
    lead_b: int,
    t: float,
) -> np.ndarray:
    """Ridgerunner diameter-form column: 0.5 * n̂ distributed (see stepper.c)."""
    return 0.5 * fractional_strut_gradient_full(pts, lead_a, s, lead_b, t)


def minrad_constraint_value(pts: np.ndarray, vertex: int, lambda_curv: float = 1.0) -> float:
    """Simple polygonal turning-radius proxy: g = MinRad - lambda*a style not used;
    return local radius estimate for FD tests only.
    """
    n = len(pts)
    i = int(vertex) % n
    a = pts[(i - 1) % n]
    b = pts[i]
    c = pts[(i + 1) % n]
    u = b - a
    v = c - b
    lu = np.linalg.norm(u)
    lv = np.linalg.norm(v)
    if lu < 1e-15 or lv < 1e-15:
        return 0.0
    cosang = float(np.clip(np.dot(u, v) / (lu * lv), -1.0, 1.0))
    ang = float(np.arccos(cosang))
    if ang < 1e-12:
        return 1e6
    # circumradius-like local estimate
    return float(0.5 / np.tan(0.5 * ang))


def minrad_gradient_fd(pts: np.ndarray, vertex: int, eps: float = FD_STEP) -> np.ndarray:
    """Finite-difference gradient of local minrad proxy (diagnostic)."""
    g = np.zeros_like(pts)
    i = int(vertex) % len(pts)
    for neigh in ((i - 1) % len(pts), i, (i + 1) % len(pts)):
        for k in range(3):
            pp = pts.copy()
            pm = pts.copy()
            pp[neigh, k] += eps
            pm[neigh, k] -= eps
            g[neigh, k] = (
                minrad_constraint_value(pp, i) - minrad_constraint_value(pm, i)
            ) / (2 * eps)
    return g


def _nnls(A: np.ndarray, b: np.ndarray) -> np.ndarray:
    try:
        from scipy.optimize import nnls

        lam, _ = nnls(A, b)
        return lam
    except Exception:
        lam, *_ = np.linalg.lstsq(A, b, rcond=None)
        return np.maximum(lam, 0.0)


def _svd_stats(A: np.ndarray) -> dict[str, Any]:
    try:
        s = np.linalg.svd(A, compute_uv=False)
    except Exception:
        return {"singular_values_head": [], "cond_A": None, "numerical_rank": None}
    smax = float(s.max()) if len(s) else None
    pos = s[s > 1e-12]
    smin = float(pos.min()) if len(pos) else None
    cond = (smax / smin) if (smax and smin) else None
    rank = int(np.sum(s > 1e-10 * smax)) if smax else 0
    return {
        "singular_values_head": s[:32].tolist(),
        "sigma_max": smax,
        "sigma_min_pos": smin,
        "cond_A": cond,
        "numerical_rank": rank,
        "n_sv": int(len(s)),
    }


def build_rigidity_matrix(
    pts: np.ndarray,
    strut_data: dict[str, Any],
    *,
    scale: str = "native_half",
) -> tuple[np.ndarray, list[float], list[dict[str, Any]]]:
    cols = []
    native_lams = []
    meta = []
    grad_fn = (
        fractional_strut_gradient_native_half
        if scale == "native_half"
        else fractional_strut_gradient_full
    )
    for s in strut_data.get("struts") or []:
        cols.append(
            grad_fn(
                pts,
                int(s["lead_vert_a"]),
                float(s["s"]),
                int(s["lead_vert_b"]),
                float(s["t"]),
            ).reshape(-1)
        )
        native_lams.append(float(s.get("multiplier_native") or 0.0))
        meta.append(
            {
                "lead_a": s["lead_vert_a"],
                "lead_b": s["lead_vert_b"],
                "s": s["s"],
                "t": s["t"],
            }
        )
    if not cols:
        return np.zeros((3 * len(pts), 0)), [], []
    return np.column_stack(cols), native_lams, meta


def chi_from_residual(grad: np.ndarray, resid: np.ndarray) -> float:
    gnorm = float(np.linalg.norm(grad))
    rnorm = float(np.linalg.norm(resid))
    if gnorm <= 1e-30:
        return float("nan")
    return rnorm / gnorm


def evaluate_fractional_kkt(
    pts: np.ndarray,
    strut_data: dict[str, Any],
    *,
    a_target: float = A_TARGET,
    native_residual: float | None = None,
) -> dict[str, Any]:
    """Compare conventions and report independent/native residuals."""
    grad = length_gradient(pts).reshape(-1)
    gnorm = float(np.linalg.norm(grad))

    out: dict[str, Any] = {
        "n_vertices": int(len(pts)),
        "n_struts": int(strut_data.get("n_struts") or 0),
        "n_kinks_file": int(strut_data.get("n_kinks") or 0),
        "n_kinks_modelled": 0,
        "grad_L_norm": gnorm,
        "a_target": a_target,
        "kink_note": (
            "Active MinRad/kink gradients not yet injected into A when n_mrloc=0 "
            "in final.struts; FD diagnostic helper available separately."
        ),
    }

    if out["n_struts"] == 0:
        out.update(
            {
                "chi_independent_full_plus": 1.0 if gnorm > 0 else 0.0,
                "chi_independent_native_half_force": 1.0 if gnorm > 0 else 0.0,
                "note": "no struts; independent residual = full length gradient",
            }
        )
        return out

    A_full, native_lams, meta = build_rigidity_matrix(pts, strut_data, scale="full")
    A_half, _, _ = build_rigidity_matrix(pts, strut_data, scale="native_half")

    # Independent NNLS under prompt convention: min ||∇L - A_full λ||, λ≥0
    # Empirically reproduces native residuals on v0.2.1/v0.2.2 finals.
    lam_full = _nnls(A_full, grad)
    resid_full = grad - A_full @ lam_full
    chi_full = chi_from_residual(grad, resid_full)

    # Same solve on native-half matrix (λ absorbs the factor of two).
    lam_half = _nnls(A_half, grad)
    resid_half = grad - A_half @ lam_half
    chi_half = chi_from_residual(grad, resid_half)

    # Alternate force-style residual (Aλ ≈ -∇L).
    lam_half_force = _nnls(A_half, -grad)
    resid_force = grad + A_half @ lam_half_force
    chi_force = chi_from_residual(grad, resid_force)

    # Reconstruct using preserved native compressions (unchanged).
    # Empirically A_half @ λ_native ≈ +∇L on final.struts snapshots.
    lam_nat = np.asarray(native_lams, dtype=np.float64)
    resid_nat_half = grad - A_half @ lam_nat
    chi_nat_half = chi_from_residual(grad, resid_nat_half)
    resid_nat_half_force = grad + A_half @ lam_nat
    chi_nat_half_force = chi_from_residual(grad, resid_nat_half_force)
    resid_nat_full = grad - A_full @ lam_nat
    chi_nat_full = chi_from_residual(grad, resid_nat_full)

    # Factor-of-two check: A_half should equal 0.5 A_full
    ratio = None
    try:
        denom = np.linalg.norm(A_full)
        if denom > 0:
            ratio = float(np.linalg.norm(A_half - 0.5 * A_full) / denom)
    except Exception:
        ratio = None

    svd_half = _svd_stats(A_half)
    svd_full = _svd_stats(A_full)

    # Column correlations (redundancy probe)
    corr_max = None
    try:
        norms = np.linalg.norm(A_half, axis=0)
        norms = np.maximum(norms, 1e-30)
        An = A_half / norms
        C = An.T @ An
        np.fill_diagonal(C, 0.0)
        corr_max = float(np.max(np.abs(C))) if C.size else None
    except Exception:
        corr_max = None

    out.update(
        {
            "scale_conventions": {
                "full": "A columns = ∇g for g=||P-Q||-2a (unit n̂)",
                "native_half": (
                    "A columns = 0.5*n̂ as in ridgerunner stepper.c "
                    "(diameter form / Proposition 3.3)"
                ),
                "factor_two_matrix_diff_rel": ratio,
                "factor_two_demonstrated": ratio is not None and ratio < 1e-12,
            },
            "independent_nnls_full_A_eq_gradL": {
                "chi_KKT": chi_full,
                "residual_norm": float(np.linalg.norm(resid_full)),
                "multipliers_fitted_nonneg": bool(np.all(lam_full >= -1e-12)),
                "sign_convention": "min ||∇L - A_full λ||, λ≥0",
            },
            "independent_nnls_native_half_A_eq_gradL": {
                "chi_KKT": chi_half,
                "residual_norm": float(np.linalg.norm(resid_half)),
                "multipliers_fitted_nonneg": bool(np.all(lam_half >= -1e-12)),
                "sign_convention": "min ||∇L - A_half λ||, λ≥0 (λ absorbs 1/2)",
            },
            "independent_nnls_native_half_force_alt": {
                "chi_KKT": chi_force,
                "residual_norm": float(np.linalg.norm(resid_force)),
                "multipliers_fitted_nonneg": bool(np.all(lam_half_force >= -1e-12)),
                "sign_convention": "min ||∇L + A_half λ|| (resolve_force-style alt)",
            },
            "native_multiplier_reconstruction": {
                "chi_using_A_half_minus": chi_nat_half,
                "chi_using_A_half_plus_force": chi_nat_half_force,
                "chi_using_A_full_minus": chi_nat_full,
                "multipliers_original_preserved": native_lams[:20],
                "n_multipliers_preserved": int(len(native_lams)),
                "note": (
                    "Original solver multipliers not overwritten. "
                    "On final.struts snapshots, A_half@λ_native aligns with +∇L; "
                    "chi_using_A_half_minus matches the logged residual."
                ),
            },
            "primary_independent_chi": chi_full,
            "primary_convention": "full_A_eq_gradL (matches external fractional KKT targets)",
            "rigidity_matrix_shape": [int(A_half.shape[0]), int(A_half.shape[1])],
            "svd_A_half": svd_half,
            "svd_A_full": svd_full,
            "max_abs_column_correlation_A_half": corr_max,
            "native_residual_reported": native_residual,
            "abs_diff_primary_vs_native": (
                None
                if native_residual is None
                else abs(float(chi_full) - float(native_residual))
            ),
            "strut_meta_sample": meta[:10],
        }
    )
    return out


def verify_gradient_finite_difference(
    pts: np.ndarray,
    strut: dict[str, Any],
    *,
    eps: float = FD_STEP,
    scale: str = "full",
) -> dict[str, Any]:
    """Central-difference check of one fractional strut gradient."""
    lead_a, s = int(strut["lead_vert_a"]), float(strut["s"])
    lead_b, t = int(strut["lead_vert_b"]), float(strut["t"])
    analytic = (
        fractional_strut_gradient_native_half(pts, lead_a, s, lead_b, t)
        if scale == "native_half"
        else fractional_strut_gradient_full(pts, lead_a, s, lead_b, t)
    )

    def gval(x: np.ndarray) -> float:
        p, q = strut_endpoints(
            x,
            {
                "lead_vert_a": lead_a,
                "s": s,
                "lead_vert_b": lead_b,
                "t": t,
            },
        )
        dist = float(np.linalg.norm(p - q))
        return 0.5 * dist if scale == "native_half" else dist

    fd = np.zeros_like(pts)
    for i in range(len(pts)):
        for k in range(3):
            pp = pts.copy()
            pm = pts.copy()
            pp[i, k] += eps
            pm[i, k] -= eps
            fd[i, k] = (gval(pp) - gval(pm)) / (2 * eps)

    diff = analytic - fd
    an = float(np.linalg.norm(analytic))
    dn = float(np.linalg.norm(diff))
    rel = dn / an if an > 1e-30 else dn
    ok = (dn <= FD_GRAD_ABS_TOL) or (rel <= FD_GRAD_REL_TOL)
    return {
        "ok": bool(ok),
        "abs_err": dn,
        "rel_err": rel,
        "scale": scale,
        "lead_a": lead_a,
        "lead_b": lead_b,
        "s": s,
        "t": t,
    }


def audit_geometry_struts(
    pts: np.ndarray,
    struts_path: str | None,
    *,
    a_target: float = A_TARGET,
    native_residual: float | None = None,
    fd_samples: int = 5,
) -> dict[str, Any]:
    data = (
        parse_struts_file_fractional(struts_path)
        if struts_path
        else {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0, "parse_ok": False}
    )
    from .struts import reconstruct_strut_distances

    dist_audit = reconstruct_strut_distances(pts, data) if data.get("n_struts") else None
    kkt = evaluate_fractional_kkt(
        pts, data, a_target=a_target, native_residual=native_residual
    )
    fd_reports = []
    for s in (data.get("struts") or [])[:fd_samples]:
        fd_reports.append(verify_gradient_finite_difference(pts, s, scale="full"))
        fd_reports.append(
            verify_gradient_finite_difference(pts, s, scale="native_half")
        )
    return {
        "strut_parse": {
            "n_struts": data.get("n_struts"),
            "n_kinks": data.get("n_kinks"),
            "source": data.get("source"),
            "parse_ok": data.get("parse_ok"),
            "format": data.get("format"),
            "legacy_parser_bug_note": data.get("legacy_parser_bug_note"),
            "raw_header": data.get("raw_header"),
        },
        "distance_reconstruction": dist_audit,
        "fractional_kkt": kkt,
        "fd_gradient_checks": fd_reports,
        "fd_all_ok": all(r.get("ok") for r in fd_reports) if fd_reports else None,
    }
