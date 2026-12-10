"""Independent constrained-gradient / KKT audit helpers.

Uses strut endpoint differences as approximate active constraint gradients
for the length objective. Original Ridgerunner multipliers are preserved
separately when present and never overwritten.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .contact_map import parse_struts_file


def length_gradient(pts: np.ndarray) -> np.ndarray:
    """Polygonal closed-curve length gradient wrt vertex positions (3N)."""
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


def strut_constraint_gradient(pts: np.ndarray, ia: int, ib: int, a_target: float) -> np.ndarray:
    """Gradient of g = |x_a - x_b| - 2 a_target (approximate vertex-vertex strut)."""
    n = len(pts)
    g = np.zeros_like(pts)
    ia %= n
    ib %= n
    d = pts[ia] - pts[ib]
    dist = float(np.linalg.norm(d))
    if dist < 1e-15:
        return g
    u = d / dist
    g[ia] += u
    g[ib] -= u
    return g


def nnls_chi_kkt(
    pts: np.ndarray,
    strut_data: dict[str, Any],
    *,
    a_target: float = 0.5,
) -> dict[str, Any]:
    """Solve min_{λ≥0} ||A λ - ∇L|| and report χ_KKT = ||∇L - Aλ|| / ||∇L||.

    Sign convention: columns of A are ∇g_j for g_j = dist - 2a ≥ 0;
    stationarity −∇L + Aλ = 0 ⇔ Aλ = ∇L.
    """
    grad = length_gradient(pts).reshape(-1)
    cols = []
    original_lambdas = []
    for s in strut_data.get("struts") or []:
        cols.append(
            strut_constraint_gradient(
                pts, int(s["vertex_a"]), int(s["vertex_b"]), a_target
            ).reshape(-1)
        )
        original_lambdas.append(s.get("multiplier_lambda"))
    # Kinks omitted unless we have a reliable minrad gradient model.
    if not cols:
        gnorm = float(np.linalg.norm(grad))
        return {
            "chi_KKT_independent": 1.0 if gnorm > 0 else 0.0,
            "n_active_struts": 0,
            "n_active_kinks_modelled": 0,
            "grad_L_norm": gnorm,
            "residual_norm": gnorm,
            "multipliers_fitted": [],
            "multipliers_original_preserved": original_lambdas,
            "sign_convention": "A=∇g, solve Aλ≈∇L, λ≥0",
            "note": "no struts; independent residual = full length gradient",
        }

    A = np.column_stack(cols)
    # Nonnegative least squares via scipy if available, else projected LS.
    try:
        from scipy.optimize import nnls

        lam, _ = nnls(A, grad)
    except Exception:
        lam, *_ = np.linalg.lstsq(A, grad, rcond=None)
        lam = np.maximum(lam, 0.0)

    approx = A @ lam
    resid = grad - approx
    gnorm = float(np.linalg.norm(grad))
    rnorm = float(np.linalg.norm(resid))
    chi = rnorm / gnorm if gnorm > 1e-30 else float("nan")

    # Singular values / condition
    try:
        s = np.linalg.svd(A, compute_uv=False)
        smax = float(s.max()) if len(s) else None
        smin = float(s[s > 1e-12].min()) if np.any(s > 1e-12) else None
        cond = (smax / smin) if (smax and smin) else None
        rank = int(np.sum(s > 1e-10 * smax)) if smax else 0
    except Exception:
        s = np.array([])
        smax = smin = cond = None
        rank = None

    return {
        "chi_KKT_independent": chi,
        "n_active_struts": int(A.shape[1]),
        "n_active_kinks_modelled": 0,
        "rigidity_matrix_shape": [int(A.shape[0]), int(A.shape[1])],
        "grad_L_norm": gnorm,
        "residual_norm": rnorm,
        "multipliers_fitted": lam.tolist(),
        "multipliers_original_preserved": original_lambdas,
        "multipliers_nonnegative_fitted": bool(np.all(lam >= -1e-12)),
        "singular_values": s.tolist() if hasattr(s, "tolist") else [],
        "sigma_max": smax,
        "sigma_min_pos": smin,
        "cond_A": cond,
        "numerical_rank": rank,
        "singular_value_cutoff": 1e-10,
        "sign_convention": "A=∇g for g=|xa-xb|-2a; solve min||Aλ-∇L||, λ≥0",
        "note": (
            "Vertex-vertex strut model; fractional-edge struts and kink gradients "
            "are not fully reconstructed. Original solver multipliers preserved separately."
        ),
    }


def audit_from_files(pts: np.ndarray, struts_path: str | None, *, a_target: float = 0.5) -> dict[str, Any]:
    data = parse_struts_file(struts_path) if struts_path else {"struts": [], "kinks": []}
    return {
        "strut_parse": {
            "n_struts": data.get("n_struts"),
            "n_kinks": data.get("n_kinks"),
            "source": data.get("source"),
        },
        "independent_kkt": nnls_chi_kkt(pts, data, a_target=a_target),
    }
