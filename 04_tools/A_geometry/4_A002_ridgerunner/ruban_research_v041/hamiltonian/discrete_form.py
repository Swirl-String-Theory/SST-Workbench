"""Phase C: polygonal pullback two-form A_h and compatibility diagnostics."""

from __future__ import annotations

from typing import Any

import numpy as np

from ruban_research_v041.constants import AH_RANK_ABS_TOL, AH_RANK_REL_TOL, GAMMA_NORM, RHO_F_NORM
from ruban_research_v041.hashutil import dump_json
from ruban_research_v041.hamiltonian.energy import vertex_hamiltonian_gradient
from ruban_research_v041.paths import OUTPUTS, ensure_out_dirs


def _cross_matrix(e: np.ndarray) -> np.ndarray:
    x, y, z = e
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]], dtype=np.float64)


def assemble_Ah(
    pts: np.ndarray,
    *,
    gamma: float = GAMMA_NORM,
    rho_f: float = RHO_F_NORM,
) -> np.ndarray:
    """Global 3N×3N antisymmetric A_h from edge-local (1/3, 1/6) blocks."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    A = np.zeros((3 * n, 3 * n), dtype=np.float64)
    pref = rho_f * gamma
    for j in range(n):
        e = p[(j + 1) % n] - p[j]
        C = pref * _cross_matrix(e)
        blocks = ((j, j, 1.0 / 3.0), (j, (j + 1) % n, 1.0 / 6.0), ((j + 1) % n, j, 1.0 / 6.0), ((j + 1) % n, (j + 1) % n, 1.0 / 3.0))
        for ia, ib, w in blocks:
            A[3 * ia : 3 * ia + 3, 3 * ib : 3 * ib + 3] += w * C
    return A


def diagnose_Ah(pts: np.ndarray, delta: float) -> dict[str, Any]:
    A = assemble_Ah(pts)
    antisym = float(np.linalg.norm(A + A.T) / (np.linalg.norm(A) + 1e-30))
    # Skew-symmetric → pure imaginary eigenvalues; use SVD for numerical rank
    _, s, _ = np.linalg.svd(A)
    smax = float(s[0]) if s.size else 0.0
    tol = max(AH_RANK_ABS_TOL, AH_RANK_REL_TOL * smax)
    rank = int(np.sum(s > tol))
    grad = vertex_hamiltonian_gradient(pts, delta, order=8).reshape(-1)
    # Nullspace from small singular vectors
    null_mask = s <= tol
    Vt = np.linalg.svd(A, full_matrices=True)[2]
    null_vecs = Vt[null_mask] if np.any(null_mask) else np.zeros((0, A.shape[0]))
    compat = []
    for k, nvec in enumerate(null_vecs[:12]):
        compat.append({"k": k, "n_dot_grad": float(np.dot(nvec, grad)), "n_norm": float(np.linalg.norm(nvec))})
    # Pseudoinverse solve A Xdot = grad
    cutoffs = [1e-8, 1e-10, 1e-12, 1e-14]
    pinv_rows = []
    for c in cutoffs:
        Xp = np.linalg.pinv(A, rcond=c)
        xdot = Xp @ grad
        resid = A @ xdot - grad
        pinv_rows.append(
            {
                "rcond": c,
                "resid_norm": float(np.linalg.norm(resid)),
                "xdot_norm": float(np.linalg.norm(xdot)),
                "instantaneous_dH": float(np.dot(grad, xdot)),
            }
        )
    return {
        "Ng": len(pts),
        "antisymmetry_rel": antisym,
        "singular_values_head": s[:12].tolist(),
        "rank": rank,
        "rank_tol": tol,
        "nullspace_dim": int(A.shape[0] - rank),
        "nullspace_compatibility": compat,
        "pseudoinverse_sensitivity": pinv_rows,
        "grad_norm": float(np.linalg.norm(grad)),
    }


def run() -> dict[str, Any]:
    ensure_out_dirs()
    from ruban_research_v041.geometry.loaders import circular_ring, polygon_length, sample_polygon

    ring = circular_ring(32)["points"]
    ruban = sample_polygon(64)
    L = polygon_length(ruban)
    delta = 0.05 * L
    reports = {
        "RING_N32": diagnose_Ah(ring, 0.05 * polygon_length(ring)),
        "Ruban_N64": diagnose_Ah(ruban, delta),
    }
    dump_json(OUTPUTS / "discrete" / "discrete_symplectic_matrix_validation.json", reports)
    dump_json(
        OUTPUTS / "discrete" / "nullspace_compatibility.json",
        {k: v["nullspace_compatibility"] for k, v in reports.items()},
    )
    return reports


def main() -> None:
    r = run()
    for k, v in r.items():
        print(k, "rank", v["rank"], "antisym", v["antisymmetry_rel"], "pinv0", v["pseudoinverse_sensitivity"][0])


if __name__ == "__main__":
    main()
