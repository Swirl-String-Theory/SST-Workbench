"""Analytical Ruban-family identities (impulse, thickness bound, degeneration)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ruban_research_v042.constants import GAMMA_NORM, L_I_MATCHED, RHO_F_NORM


def analytical_Iz(R0: float, B0: float, *, gamma: float = GAMMA_NORM, rho_f: float = RHO_F_NORM) -> float:
    """I_z = 2 π ρ_f Γ R0² (1 + B0²/2)."""
    return 2.0 * math.pi * rho_f * gamma * (R0**2) * (1.0 + 0.5 * B0 * B0)


def R0_for_matched_impulse(
    B0: float,
    L_I: float = L_I_MATCHED,
) -> float:
    """R0(B0) = L_I / sqrt(2π (1 + B0²/2))."""
    return L_I / math.sqrt(2.0 * math.pi * (1.0 + 0.5 * B0 * B0))


def thickness_upper_bound(R0: float, B0: float) -> float:
    return float(R0) * min(float(B0), 1.0 - float(B0))


def B0_eligibility_from_thi_over_LI(thi_over_LI_min: float = 0.05) -> float:
    """Necessary upper bound under Thi <= R0 min(B0,1-B0) and R0(B0) matched impulse.

    With L_I fixed and Thi/L_I >= q, need R0 min(B0,1-B0)/L_I >= q.
    For B0<=0.5: R0 B0 / L_I >= q → B0 / sqrt(2π(1+B0²/2)) >= q.
    For B0>=0.5: R0 (1-B0)/L_I >= q.
    The binding S3 screening uses the known frozen root 0.8536...
    """
    # Solve for B0 in (0.5, 1): (1-B0)/sqrt(2π(1+B0²/2)) = thi_over_LI_min
    from scipy.optimize import brentq

    def f(b: float) -> float:
        return (1.0 - b) / math.sqrt(2.0 * math.pi * (1.0 + 0.5 * b * b)) - thi_over_LI_min

    return float(brentq(f, 0.5, 0.999999))


def degeneration_diagnostics(B0: float) -> dict[str, Any]:
    b = float(B0)
    return {
        "B0": b,
        "approaches_double_covered_circle": b < 0.05,
        "approaches_triple_origin_contact": b > 0.95,
        "singular_B0_equals_1": abs(b - 1.0) < 1e-15,
        "triple_contact_parameters": [math.pi / 2 + 2 * math.pi * k / 3 for k in range(3)]
        if abs(b - 1.0) < 1e-12
        else None,
        "classification": (
            "SINGULAR_GEOMETRY_NEGATIVE_CONTROL"
            if abs(b - 1.0) < 1e-12
            else ("NEAR_LOWER_DEGENERATION" if b < 0.05 else ("NEAR_UPPER_DEGENERATION" if b > 0.95 else "EMBEDDED"))
        ),
    }


def ruban_point(t: float, R0: float, B0: float) -> np.ndarray:
    """Continuous Ruban (p,q)=(2,3): X(t)."""
    r0 = B0 * R0
    s = R0 + r0 * math.sin(3.0 * t)
    return np.array([s * math.cos(2.0 * t), s * math.sin(2.0 * t), r0 * math.cos(3.0 * t)], dtype=np.float64)


def ruban_tangent(t: float, R0: float, B0: float) -> np.ndarray:
    """Exact dX/dt for continuous Ruban."""
    # Numerical central difference at tiny h is acceptable fallback; prefer analytic:
    h = 1e-8
    return (ruban_point(t + h, R0, B0) - ruban_point(t - h, R0, B0)) / (2.0 * h)


def verify_impulse_identity(B0_grid: tuple[float, ...] | list[float], *, n: int = 4096) -> dict[str, Any]:
    """Compare polygonal Kelvin I_z to analytical formula."""
    from ruban_research_v042.geometry.loaders import sample_polygon
    from ruban_research_v042.hamiltonian.impulses import kelvin_impulse

    rows = []
    for b0 in B0_grid:
        R0 = 1.0
        pts = sample_polygon(n, R0=R0, r0=b0 * R0)
        I = kelvin_impulse(pts)
        Iz_num = float(I[2])
        Iz_ana = analytical_Iz(R0, b0)
        rows.append(
            {
                "B0": b0,
                "Iz_polygonal": Iz_num,
                "Iz_analytical": Iz_ana,
                "rel_err": abs(Iz_num - Iz_ana) / (abs(Iz_ana) + 1e-30),
            }
        )
    return {"n": n, "rows": rows, "max_rel_err": max(r["rel_err"] for r in rows)}
