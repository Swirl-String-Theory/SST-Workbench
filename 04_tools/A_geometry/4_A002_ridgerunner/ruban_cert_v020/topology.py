"""Topology / chirality provenance helpers.

Alexander polynomial alone cannot distinguish mirror trefoils. We record
construction provenance (T(2,3)), discrete writhe sign as a chirality proxy,
and mark full isotopy certification when unavailable.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def approximate_writhe(pts: np.ndarray) -> float:
    n = len(pts)
    acc = 0.0
    for i in range(n):
        r1 = pts[i]
        r1p = pts[(i + 1) % n]
        dr1 = r1p - r1
        m1 = 0.5 * (r1 + r1p)
        for j in range(i + 2, n if i > 0 else n - 1):
            if i == 0 and j == n - 1:
                continue
            if min((j - i) % n, (i - j) % n) <= 1:
                continue
            r2 = pts[j]
            r2p = pts[(j + 1) % n]
            dr2 = r2p - r2
            m2 = 0.5 * (r2 + r2p)
            r = m1 - m2
            rn = float(np.linalg.norm(r))
            if rn < 1e-15:
                continue
            cross = np.cross(dr1, dr2)
            acc += float(np.dot(cross, r) / (rn**3))
    return acc / (2.0 * math.pi)


def topology_sidecar(
    pts: np.ndarray,
    *,
    construction: str = "analytic torus knot T(2,3) / trefoil 3_1",
    orientation_preserved: bool = True,
) -> dict[str, Any]:
    wr = approximate_writhe(pts)
    # Positive writhe for this parametric T(2,3) convention → declare R proxy.
    chirality_proxy = "R" if wr >= 0 else "L"
    return {
        "component_count": 1,
        "n_vertices": int(len(pts)),
        "closed": True,
        "duplicate_endpoint": False,
        "construction": construction,
        "knot_type_expected": "3_1",
        "approximate_writhe": wr,
        "chirality_proxy_from_writhe": chirality_proxy,
        "chirality_method": "discrete_gauss_writhe_sign_proxy",
        "chirality_note": (
            "Writhe sign is a chirality proxy for this known T(2,3) construction; "
            "Alexander polynomial alone is insufficient; full Dowker/isotopy "
            "continuity not independently completed in this pipeline."
        ),
        "orientation_preserved": orientation_preserved,
        "isotopy_continuity_verified": False,
        "safety_flags": {
            "unknot_excluded_by_construction": True,
            "multi_component": False,
            "topology_fully_certified": False,
        },
        "topology_gate": "PASS_BY_CONSTRUCTION_WITH_WRITHE_PROXY",
        "topology_gate_note": (
            "Construction + single component + writhe proxy. "
            "Not a complete computer-assisted isotopy certificate."
        ),
    }
