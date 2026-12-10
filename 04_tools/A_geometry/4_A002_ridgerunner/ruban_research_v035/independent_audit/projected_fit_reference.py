"""Independent projected normal residual fit (SVD/QR least squares)."""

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

    Returns relative normal residual sqrt(min Q / Σ w |P_⊥ v|^2).
    """
    x = np.asarray(positions, dtype=np.float64)
    v = np.asarray(velocities, dtype=np.float64)
    t = np.asarray(tangents, dtype=np.float64)
    w = np.asarray(weights, dtype=np.float64)
    n = len(x)
    # Normalise tangents
    tn = np.linalg.norm(t, axis=1)
    t = t / np.maximum(tn, 1e-30)[:, None]
    Xc = np.average(x, axis=0, weights=w)
    r = x - Xc

    # Build weighted least-squares for [U, Ω] in R^6.
    # P_⊥ (U + Ω × r) ≈ P_⊥ v
    # For each point: P_⊥ U - P_⊥ [r]_× Ω = P_⊥ v
    A_rows = []
    b_rows = []
    denom = 0.0
    abs_num_parts = []
    for i in range(n):
        P = np.eye(3) - np.outer(t[i], t[i])
        wi = math_sqrt(w[i])
        # U part
        PU = wi * P
        # Ω part: P @ (-[r]_x) = P @ skew(-r) ; v ≈ U + Ω×r ⇒ U - [r]_× Ω
        rx = _skew(r[i])
        POm = wi * (P @ (-rx))
        A_rows.append(np.hstack([PU, POm]))
        rhs = wi * (P @ v[i])
        b_rows.append(rhs)
        pv = P @ v[i]
        denom += float(w[i] * np.dot(pv, pv))
        abs_num_parts.append(float(w[i] * np.dot(pv, pv)))

    A = np.vstack(A_rows)
    b = np.concatenate(b_rows)
    # SVD least squares
    U_mat, S, Vt = np.linalg.svd(A, full_matrices=False)
    rank = int(np.sum(S > 1e-12 * S[0])) if S.size else 0
    S_inv = np.array([1.0 / s if s > 1e-12 * S[0] else 0.0 for s in S])
    coeff = Vt.T @ (S_inv * (U_mat.T @ b))
    U_vec = coeff[:3]
    Omega = coeff[3:]
    pred = A @ coeff
    resid = b - pred
    min_q = float(np.dot(resid, resid))
    rel = math_sqrt(min_q / denom) if denom > 1e-30 else float("nan")
    # Absolute normal RMS of raw projected velocity (same normalisation as inputs)
    abs_rms = math_sqrt(denom / max(float(np.sum(w)), 1e-30))
    return {
        "relative_normal_residual": rel,
        "absolute_normal_rms_velocity": abs_rms,
        "min_Q": min_q,
        "denominator": denom,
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
