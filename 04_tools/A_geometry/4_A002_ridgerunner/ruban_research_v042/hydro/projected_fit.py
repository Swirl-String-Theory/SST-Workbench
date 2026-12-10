"""Production projected rigid-motion fit (IUT) — independent QR/lstsq lane.

Must not import independent_audit.projected_fit_reference.
"""

from __future__ import annotations

from typing import Any

import numpy as np


def _skew(v: np.ndarray) -> np.ndarray:
    x, y, z = v
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]], dtype=np.float64)


def projected_normal_residual(
    positions: np.ndarray,
    velocities: np.ndarray,
    tangents: np.ndarray,
    weights: np.ndarray,
) -> dict[str, Any]:
    """Direct projected weighted least squares via QR (IUT).

    Builds the same P_⊥(v - U - Ω×r) system as the reference, solved with
    numpy.linalg.lstsq (QR-based), not SVD of the reference module.
    """
    x = np.asarray(positions, dtype=np.float64)
    v = np.asarray(velocities, dtype=np.float64)
    t = np.asarray(tangents, dtype=np.float64)
    w = np.asarray(weights, dtype=np.float64)
    tn = np.linalg.norm(t, axis=1)
    t = t / np.maximum(tn, 1e-30)[:, None]
    Xc = np.average(x, axis=0, weights=w)
    r = x - Xc

    A_rows = []
    b_rows = []
    denom = 0.0
    for i in range(len(x)):
        P = np.eye(3) - np.outer(t[i], t[i])
        sw = float(np.sqrt(max(w[i], 0.0)))
        A_rows.append(np.hstack([sw * P, sw * (P @ (-_skew(r[i])))]))
        b_rows.append(sw * (P @ v[i]))
        pv = P @ v[i]
        denom += float(w[i] * np.dot(pv, pv))

    A = np.vstack(A_rows)
    b = np.concatenate(b_rows)
    coeff, residuals, rank, sv = np.linalg.lstsq(A, b, rcond=1e-12)
    pred = A @ coeff
    resid = b - pred
    min_q = float(np.dot(resid, resid))
    sum_w = float(np.sum(w))
    rel = float(np.sqrt(min_q / denom)) if denom > 1e-30 else float("nan")
    abs_rms = float(np.sqrt(min_q / max(sum_w, 1e-30)))
    U_vec, Omega = coeff[:3], coeff[3:]
    max_res = 0.0
    total_rms_num = 0.0
    for i in range(len(x)):
        P = np.eye(3) - np.outer(t[i], t[i])
        rn = P @ (v[i] - U_vec - np.cross(Omega, r[i]))
        max_res = max(max_res, float(np.linalg.norm(rn)))
        total_rms_num += float(w[i] * np.dot(v[i], v[i]))
    return {
        "relative_normal_residual": rel,
        "relative_status": "RESOLVED" if denom > 1e-30 else "UNRESOLVED",
        "absolute_normal_rms": abs_rms,
        "raw_projected_velocity_rms": float(np.sqrt(denom / max(sum_w, 1e-30))),
        "max_normal_residual": max_res,
        "total_rms_speed": float(np.sqrt(total_rms_num / max(sum_w, 1e-30))),
        "min_Q": min_q,
        "denominator": denom,
        "sum_weights": sum_w,
        "U": U_vec.tolist(),
        "Omega": Omega.tolist(),
        "Xc": Xc.tolist(),
        "matrix_rank": int(rank),
        "singular_values": np.asarray(sv[:6], dtype=float).tolist() if sv is not None else [],
        "solver": "numpy.linalg.lstsq_QR",
    }
