"""Complete independent KKT: struts + active MinRad branches."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ruban_research_v030.fractional_kkt import (  # noqa: E402
    _nnls,
    _svd_stats,
    build_rigidity_matrix,
    chi_from_residual,
    length_gradient,
)
from ruban_research_v030.struts import (  # noqa: E402
    parse_struts_file_fractional,
    reconstruct_strut_distances,
)
from ruban_research_v031.minrad import (  # noqa: E402
    active_kink_columns,
    detect_active_minrad,
    minrad_branches_at,
    verify_minrad_gradient,
)


def evaluate_complete_kkt(
    pts: np.ndarray,
    strut_data: dict[str, Any],
    *,
    a_target: float = 0.5,
    native_residual: float | None = None,
    normalize_kink_columns: bool = False,
    use_independent_contacts: bool = False,
    independent_eps: float = 1e-4,
) -> dict[str, Any]:
    grad = length_gradient(pts).reshape(-1)
    gnorm = float(np.linalg.norm(grad))
    n = len(pts)

    A_strut, strut_lams, strut_meta = build_rigidity_matrix(
        pts, strut_data, scale="full"
    )
    A_strut_half, _, _ = build_rigidity_matrix(pts, strut_data, scale="native_half")

    # Strut-only independent NNLS (historical incomplete residual)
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
        detected = detect_active_minrad(
            pts, a_target=a_target, eps_active=independent_eps
        )
        # Convert detected to kink-row style for column builder
        kink_rows = [
            {
                "vertex": d["vertex"],
                "mr": d["mr"],
                "multiplier_native": 0.0,
                "compression": 0.0,
                "branch": d["branch"],
            }
            for d in detected
        ]
        # Force branch from detection rather than mr-match
        cols_k = []
        meta_k = []
        from ruban_research_v031.minrad import minrad_gradient_analytical

        for d in detected:
            col = minrad_gradient_analytical(pts, d["vertex"], d["branch"]).reshape(-1)
            if normalize_kink_columns:
                cn = float(np.linalg.norm(col))
                if cn > 1e-30:
                    col = col / cn
            cols_k.append(col)
            meta_k.append(d)
        A_kink = (
            np.column_stack(cols_k)
            if cols_k
            else np.zeros((3 * n, 0))
        )
        kink_lams = [0.0] * len(cols_k)
        kink_meta = meta_k
        contact_mode = "independent_detection"
    else:
        A_kink, kink_lams, kink_meta = active_kink_columns(
            pts,
            kinks_native,
            a_target=a_target,
            normalize_columns=normalize_kink_columns,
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

    # Native multiplier reconstruction (often zeros for kinks on final.struts)
    n_s = A_strut.shape[1]
    n_k = A_kink.shape[1]
    native_all = np.asarray(list(strut_lams) + list(kink_lams), dtype=np.float64)
    chi_native_recon = None
    native_mult_all_zero = bool(np.all(np.abs(native_all) <= 1e-15)) if len(native_all) else True
    if A_full.shape[1] == len(native_all) and len(native_all):
        # Full-A with native multipliers (struts use full columns; kink grads unnormalized)
        resid_nat = grad - A_full @ native_all
        chi_native_recon = chi_from_residual(grad, resid_nat)

    # Also try native-half struts + kink for comparison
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

    abs_diff = (
        None
        if native_residual is None
        else abs(float(chi_complete) - float(native_residual))
    )

    # Dual feasibility / complementary slackness diagnostics on fitted multipliers
    dual_ok = bool(np.all(lam_full >= -1e-12)) if len(lam_full) else True
    # Complementary slackness proxy: inactive contacts should have ~0 multiplier
    # (here all modelled contacts are treated as active by construction)

    return {
        "n_vertices": int(n),
        "n_struts": int(strut_data.get("n_struts") or 0),
        "n_kinks_file": int(strut_data.get("n_kinks") or 0),
        "n_kinks_modelled": int(n_k),
        "contact_mode": contact_mode,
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
        "native_reconstruction_note": (
            "NNLS fit is an independent solve, not reconstruction of unavailable "
            "native multipliers."
            if native_mult_all_zero
            else "Native multipliers nonzero; reconstruction reported separately."
        ),
        "dual_feasibility_fitted": dual_ok,
        "kink_meta": kink_meta,
        "strut_meta_sample": strut_meta[:5],
        "svd_complete": _svd_stats(A_full) if A_full.shape[1] else {},
        "fitted_multipliers_strut_head": lam_full[: min(10, n_s)].tolist() if len(lam_full) else [],
        "fitted_multipliers_kink": (
            lam_full[n_s:].tolist() if len(lam_full) >= n_s else []
        ),
        "primary_convention": "full_A_strut + analytical_MinRad_branch, NNLS min ||gradL - A lambda||",
    }


def audit_candidate_complete_kkt(
    pts: np.ndarray,
    struts_path: str | Path | None,
    *,
    a_target: float = 0.5,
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
        dm = abs(float(info["R_minus"]) - float(k["mr"]))
        dp = abs(float(info["R_plus"]) - float(k["mr"]))
        br = "minus" if dm <= dp else "plus"
        kink_grad_reports.append(verify_minrad_gradient(pts, int(k["vertex"]), br))

    kkt_native = evaluate_complete_kkt(
        pts,
        data,
        a_target=a_target,
        native_residual=native_residual,
        use_independent_contacts=False,
        normalize_kink_columns=False,
    )
    kkt_native_norm = evaluate_complete_kkt(
        pts,
        data,
        a_target=a_target,
        native_residual=native_residual,
        use_independent_contacts=False,
        normalize_kink_columns=True,
    )
    kkt_indep = evaluate_complete_kkt(
        pts,
        data,
        a_target=a_target,
        native_residual=native_residual,
        use_independent_contacts=True,
        normalize_kink_columns=False,
    )

    # Expected historical kink locations for T05
    expected = {
        64: ("plus", 0.499996),
        65: ("minus", 0.499996),
        164: ("plus", 0.499996),
        165: ("minus", 0.499996),
        264: ("plus", 0.499997),
        265: ("minus", 0.499999),
    }
    loc_check = []
    for k in data.get("kinks") or []:
        i = int(k["vertex"])
        info = minrad_branches_at(pts, i)
        loc_check.append(
            {
                "vertex": i,
                "mr_file": float(k["mr"]),
                "R_minus": info["R_minus"],
                "R_plus": info["R_plus"],
                "expected": expected.get(i),
            }
        )

    return {
        "candidate_id": candidate_id,
        "strut_parse": {
            "n_struts": data.get("n_struts"),
            "n_kinks": data.get("n_kinks"),
            "source": data.get("source"),
            "parse_ok": data.get("parse_ok"),
            "raw_header": data.get("raw_header"),
        },
        "distance_reconstruction": dist,
        "kink_locations": loc_check,
        "minrad_gradient_fd": kink_grad_reports,
        "minrad_gradient_all_ok": (
            all(r.get("ok") for r in kink_grad_reports) if kink_grad_reports else None
        ),
        "kkt_native_contacts": kkt_native,
        "kkt_native_contacts_normalized_kink_cols": kkt_native_norm,
        "kkt_independent_contacts": kkt_indep,
        "primary": {
            "chi_complete": kkt_native["chi_complete"],
            "chi_strut_only": kkt_native["chi_strut_only"],
            "abs_diff_vs_native": kkt_native["abs_diff_complete_vs_native"],
            "shape": kkt_native["rigidity_matrix_shape_complete"],
            "n_kinks_modelled": kkt_native["n_kinks_modelled"],
        },
    }
