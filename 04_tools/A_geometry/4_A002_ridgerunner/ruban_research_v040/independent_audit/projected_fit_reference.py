"""Independent projected normal residual fit (SVD least squares).

Must not import hydro/ or kernel/ IUT modules.
"""

from __future__ import annotations

from typing import Any

import numpy as np


def projected_normal_residual(
    positions: np.ndarray,
    velocities: np.ndarray,
    tangents: np.ndarray,
    weights: np.ndarray,
) -> dict[str, Any]:
    """Minimise Q = Σ w_i |P_⊥ (v_i - U - Ω × (x_i - Xc))|^2.

    ε_⊥ = sqrt(min Q / Σ w |P_⊥ v|^2)
    v_⊥,RMS = sqrt(min Q / Σ w)   # residual absolute normal RMS
    """
    x = np.asarray(positions, dtype=np.float64)
    v = np.asarray(velocities, dtype=np.float64)
    t = np.asarray(tangents, dtype=np.float64)
    w = np.asarray(weights, dtype=np.float64)
    n = len(x)
    tn = np.linalg.norm(t, axis=1)
    t = t / np.maximum(tn, 1e-30)[:, None]
    Xc = np.average(x, axis=0, weights=w)
    r = x - Xc

    A_rows = []
    b_rows = []
    denom = 0.0
    for i in range(n):
        P = np.eye(3) - np.outer(t[i], t[i])
        wi = math_sqrt(w[i])
        PU = wi * P
        rx = _skew(r[i])
        POm = wi * (P @ (-rx))
        A_rows.append(np.hstack([PU, POm]))
        b_rows.append(wi * (P @ v[i]))
        pv = P @ v[i]
        denom += float(w[i] * np.dot(pv, pv))

    A = np.vstack(A_rows)
    b = np.concatenate(b_rows)
    U_mat, S, Vt = np.linalg.svd(A, full_matrices=False)
    rank = int(np.sum(S > 1e-12 * S[0])) if S.size else 0
    S_inv = np.array([1.0 / s if s > 1e-12 * S[0] else 0.0 for s in S])
    coeff = Vt.T @ (S_inv * (U_mat.T @ b))
    U_vec = coeff[:3]
    Omega = coeff[3:]
    resid = b - A @ coeff
    min_q = float(np.dot(resid, resid))
    sum_w = float(np.sum(w))
    if denom <= 1e-30:
        rel = float("nan")
        rel_status = "UNRESOLVED"
    else:
        rel = math_sqrt(min_q / denom)
        rel_status = "RESOLVED"
    abs_rms = math_sqrt(min_q / max(sum_w, 1e-30))
    raw_proj_rms = math_sqrt(denom / max(sum_w, 1e-30))
    # Max residual in unweighted physical units: rebuild residual vectors
    max_res = 0.0
    total_rms_num = 0.0
    for i in range(n):
        P = np.eye(3) - np.outer(t[i], t[i])
        v_rigid = U_vec + np.cross(Omega, r[i])
        rn = P @ (v[i] - v_rigid)
        max_res = max(max_res, float(np.linalg.norm(rn)))
        total_rms_num += float(w[i] * np.dot(v[i], v[i]))
    total_rms = math_sqrt(total_rms_num / max(sum_w, 1e-30))
    return {
        "relative_normal_residual": rel,
        "relative_status": rel_status,
        "absolute_normal_rms": abs_rms,
        "raw_projected_velocity_rms": raw_proj_rms,
        "max_normal_residual": max_res,
        "total_rms_speed": total_rms,
        "min_Q": min_q,
        "denominator": denom,
        "sum_weights": sum_w,
        "U": U_vec.tolist(),
        "Omega": Omega.tolist(),
        "Xc": Xc.tolist(),
        "matrix_rank": rank,
        "singular_values": S[:6].tolist(),
    }


def math_sqrt(x: float) -> float:
    return float(np.sqrt(max(x, 0.0)))


def _skew(v: np.ndarray) -> np.ndarray:
    x, y, z = v
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]], dtype=np.float64)
