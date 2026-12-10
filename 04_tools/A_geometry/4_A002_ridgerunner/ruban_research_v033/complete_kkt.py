"""Complete KKT: strut columns from v030, kink columns from v033.minrad.

v031.minrad is not imported. Its cusp branch returns infinite radius.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ruban_research_v030.fractional_kkt import (
    _nnls,
    _svd_stats,
    build_rigidity_matrix,
    chi_from_residual,
    length_gradient,
)
from ruban_research_v030.struts import parse_struts_file_fractional, reconstruct_strut_distances

from .constants import (
    A_TARGET,
    TOL_COMPLEMENTARY_SLACK_REL,
    TOL_DUAL_FEAS,
    TOL_PRIMAL_FEAS_REL,
)
from .minrad import (
    active_kink_columns,
    detect_active_minrad,
    minrad_branches_at,
    minrad_gradient_analytical,
    verify_minrad_gradient,
)


def _cs_rows(
    lam: np.ndarray,
    columns: np.ndarray,
    gaps: list[float],
    scales: list[float],
    grad_norm: float,
) -> dict[str, Any]:
    """Dimensionless complementary slackness.

    λ_rel = |λ| ||column|| / ||grad L||
    g_hat = g / scale
    CS = |λ_rel g_hat| / (1 + |λ_rel|)
    """
    if lam.size == 0 or columns.size == 0:
        return {"max_cs": 0.0, "primal_max_violation": 0.0, "dual_min_lambda": 0.0, "rows": []}
    rows = []
    for i, (gap, scale) in enumerate(zip(gaps, scales)):
        col_n = float(np.linalg.norm(columns[:, i]))
        lam_i = float(lam[i])
        lam_rel = abs(lam_i) * col_n / grad_norm if grad_norm > 1e-30 else 0.0
        g_hat = float(gap) / scale if scale else float(gap)
        cs = abs(lam_rel * g_hat) / (1.0 + abs(lam_rel))
        rows.append(
            {
                "index": i,
                "lambda": lam_i,
                "lambda_rel": lam_rel,
                "g_hat": g_hat,
                "cs": cs,
            }
        )
    g_hats = [r["g_hat"] for r in rows]
    return {
        "max_cs": float(max(r["cs"] for r in rows)),
        "primal_max_violation": float(max(0.0, max((-g for g in g_hats), default=0.0))),
        "dual_min_lambda": float(np.min(lam)),
        "cs_within_tol": bool(max(r["cs"] for r in rows) <= TOL_COMPLEMENTARY_SLACK_REL),
        "primal_within_tol": bool(max(0.0, max((-g for g in g_hats), default=0.0)) <= TOL_PRIMAL_FEAS_REL),
        "dual_within_tol": bool(float(np.min(lam)) >= -TOL_DUAL_FEAS),
        "definition": "CS=|lambda_rel * g_hat|/(1+|lambda_rel|), g_hat=g/scale",
        "rows_head": rows[:8],
    }


def evaluate_complete_kkt(
    pts: np.ndarray,
    strut_data: dict[str, Any],
    *,
    a_target: float = A_TARGET,
    native_residual: float | None = None,
    normalize_kink_columns: bool = False,
    use_independent_contacts: bool = False,
    independent_eps: float = 1e-4,
) -> dict[str, Any]:
    grad = length_gradient(pts).reshape(-1)
    gnorm = float(np.linalg.norm(grad))
    n = len(pts)
    A_strut, strut_lams, strut_meta = build_rigidity_matrix(pts, strut_data, scale="full")
    A_strut_half, _, _ = build_rigidity_matrix(pts, strut_data, scale="native_half")

    if A_strut.shape[1] > 0:
        lam_s = _nnls(A_strut, grad)
        resid_s = grad - A_strut @ lam_s
        chi_strut_only = chi_from_residual(grad, resid_s)
    else:
        lam_s = np.zeros(0)
        resid_s = grad.copy()
        chi_strut_only = chi_from_residual(grad, resid_s)

    kinks_native = list(strut_data.get("kinks") or [])
    if use_independent_contacts:
        detected = detect_active_minrad(pts, a_target=a_target, eps_active=independent_eps)
        cols_k = []
        meta_k = []
        for d in detected:
            col = minrad_gradient_analytical(pts, d["vertex"], d["branch"]).reshape(-1)
            if normalize_kink_columns:
                cn = float(np.linalg.norm(col))
                if cn > 1e-30:
                    col = col / cn
            cols_k.append(col)
            meta_k.append(d)
        A_kink = np.column_stack(cols_k) if cols_k else np.zeros((3 * n, 0))
        kink_lams = [0.0] * len(cols_k)
        kink_meta = meta_k
        contact_mode = "independent_detection"
    else:
        A_kink, kink_lams, kink_meta = active_kink_columns(
            pts, kinks_native, a_target=a_target, normalize_columns=normalize_kink_columns
        )
        contact_mode = "native_contacts"

    if A_strut.shape[1] and A_kink.shape[1]:
        A_full = np.column_stack([A_strut, A_kink])
    elif A_strut.shape[1]:
        A_full = A_strut
    elif A_kink.shape[1]:
        A_full = A_kink
    else:
        A_full = np.zeros((3 * n, 0))

    if A_full.shape[1] > 0:
        lam_full = _nnls(A_full, grad)
        resid_full = grad - A_full @ lam_full
        chi_complete = chi_from_residual(grad, resid_full)
    else:
        lam_full = np.zeros(0)
        resid_full = grad.copy()
        chi_complete = chi_from_residual(grad, resid_full)

    n_s = A_strut.shape[1]
    n_k = A_kink.shape[1]
    gaps: list[float] = []
    scales: list[float] = []
    for s in strut_data.get("struts") or []:
        length = s.get("length")
        if length is None:
            from ruban_research_v030.struts import strut_endpoints

            p, q = strut_endpoints(pts, s)
            length = float(np.linalg.norm(p - q))
        gaps.append(float(length) - 2.0 * float(a_target))
        scales.append(2.0 * float(a_target))
    for meta in kink_meta:
        radius = meta.get("R_branch", meta.get("mr"))
        gaps.append(float(radius) - float(a_target))
        scales.append(float(a_target))
    # Independent detection may have more kinks than filed struts; strut gaps
    # follow the strut list that built A_strut. Trim or pad to the column count.
    if len(gaps) > A_full.shape[1]:
        gaps = gaps[: A_full.shape[1]]
        scales = scales[: A_full.shape[1]]
    while len(gaps) < A_full.shape[1]:
        gaps.append(0.0)
        scales.append(float(a_target))

    slack = _cs_rows(lam_full, A_full, gaps, scales, gnorm) if A_full.shape[1] else {
        "max_cs": 0.0,
        "primal_max_violation": 0.0,
        "dual_min_lambda": 0.0,
        "cs_within_tol": True,
        "primal_within_tol": True,
        "dual_within_tol": True,
    }

    native_all = np.asarray(list(strut_lams) + list(kink_lams), dtype=np.float64)
    chi_native_recon = None
    native_mult_all_zero = bool(np.all(np.abs(native_all) <= 1e-15)) if len(native_all) else True
    if A_full.shape[1] == len(native_all) and len(native_all):
        chi_native_recon = chi_from_residual(grad, grad - A_full @ native_all)

    if A_strut_half.shape[1] and A_kink.shape[1]:
        A_half_complete = np.column_stack([A_strut_half, A_kink])
    elif A_strut_half.shape[1]:
        A_half_complete = A_strut_half
    else:
        A_half_complete = A_kink
    chi_half_complete = None
    if A_half_complete.shape[1]:
        lam_h = _nnls(A_half_complete, grad)
        chi_half_complete = chi_from_residual(grad, grad - A_half_complete @ lam_h)

    abs_diff = None if native_residual is None else abs(float(chi_complete) - float(native_residual))
    return {
        "n_vertices": int(n),
        "n_struts": int(strut_data.get("n_struts") or A_strut.shape[1]),
        "n_kinks_file": int(strut_data.get("n_kinks") or 0),
        "n_kinks_modelled": int(n_k),
        "contact_mode": contact_mode,
        "minrad_module": "ruban_research_v033.minrad",
        "normalize_kink_columns": bool(normalize_kink_columns),
        "rigidity_matrix_shape_strut_only": [int(A_strut.shape[0]), int(A_strut.shape[1])],
        "rigidity_matrix_shape_complete": [int(A_full.shape[0]), int(A_full.shape[1])],
        "grad_L_norm": gnorm,
        "chi_strut_only": float(chi_strut_only),
        "chi_complete": float(chi_complete),
        "chi_complete_native_half_struts": chi_half_complete,
        "residual_norm_complete": float(np.linalg.norm(resid_full)),
        "residual_norm_strut_only": float(np.linalg.norm(resid_s)),
        "native_residual_reported": native_residual,
        "abs_diff_complete_vs_native": abs_diff,
        "native_multipliers_all_zero": native_mult_all_zero,
        "chi_native_multiplier_reconstruction": chi_native_recon,
        "dual_feasibility_fitted": bool(np.all(lam_full >= -TOL_DUAL_FEAS)) if len(lam_full) else True,
        "complementary_slackness": {k: v for k, v in slack.items() if k != "rows_head"},
        "kink_meta": kink_meta,
        "strut_meta_sample": strut_meta[:5],
        "svd_complete": _svd_stats(A_full) if A_full.shape[1] else {},
        "fitted_multipliers_strut_head": lam_full[: min(8, n_s)].tolist() if len(lam_full) else [],
        "fitted_multipliers_kink": lam_full[n_s:].tolist() if len(lam_full) >= n_s else [],
        "primary_convention": "full_A_strut + v033 analytical MinRad branch, NNLS",
        "a_target": float(a_target),
    }


def audit_candidate_complete_kkt(
    pts: np.ndarray,
    struts_path: str | Path | None,
    *,
    a_target: float = A_TARGET,
    native_residual: float | None = None,
    candidate_id: str | None = None,
) -> dict[str, Any]:
    data = (
        parse_struts_file_fractional(struts_path)
        if struts_path
        else {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0, "parse_ok": False}
    )
    dist = reconstruct_strut_distances(pts, data) if data.get("n_struts") else None
    kink_grad_reports = []
    for k in data.get("kinks") or []:
        info = minrad_branches_at(pts, int(k["vertex"]))
        if info.get("near_straight") and not info.get("near_cusp"):
            continue
        if info.get("degenerate") or info.get("near_cusp"):
            kink_grad_reports.append(
                {"vertex": int(k["vertex"]), "ok": False, "reason": "cusp_or_degenerate_gradient_withheld"}
            )
            continue
        dm = abs(float(info["R_minus"]) - float(k["mr"]))
        dp = abs(float(info["R_plus"]) - float(k["mr"]))
        br = "minus" if dm <= dp else "plus"
        kink_grad_reports.append(verify_minrad_gradient(pts, int(k["vertex"]), br))
    kkt_native = evaluate_complete_kkt(
        pts, data, a_target=a_target, native_residual=native_residual, use_independent_contacts=False
    )
    kkt_indep = evaluate_complete_kkt(
        pts, data, a_target=a_target, native_residual=native_residual, use_independent_contacts=True
    )
    return {
        "candidate_id": candidate_id,
        "strut_parse": {
            "n_struts": data.get("n_struts"),
            "n_kinks": data.get("n_kinks"),
            "parse_ok": data.get("parse_ok"),
        },
        "distance_reconstruction": dist,
        "minrad_gradient_fd": kink_grad_reports,
        "minrad_gradient_all_ok": (
            all(r.get("ok") for r in kink_grad_reports) if kink_grad_reports else None
        ),
        "kkt_native_contacts": kkt_native,
        "kkt_independent_contacts": kkt_indep,
        "primary": {
            "chi_complete": kkt_native["chi_complete"],
            "chi_strut_only": kkt_native["chi_strut_only"],
            "abs_diff_vs_native": kkt_native["abs_diff_complete_vs_native"],
            "shape": kkt_native["rigidity_matrix_shape_complete"],
            "n_kinks_modelled": kkt_native["n_kinks_modelled"],
            "max_cs": (kkt_native.get("complementary_slackness") or {}).get("max_cs"),
        },
    }
