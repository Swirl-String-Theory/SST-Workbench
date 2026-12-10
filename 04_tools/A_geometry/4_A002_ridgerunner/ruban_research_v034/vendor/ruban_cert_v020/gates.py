"""Canon strict-near-ideal gates with PASS/FAIL/BLOCKED/UNRESOLVED."""

from __future__ import annotations

import math
from typing import Any

from .constants import (
    CHI_KKT_MAX,
    EDGE_CV_MAX,
    EDGE_RATIO_MAX,
    EPS_600_1200_MAX,
    EPS_MULTISTART_MAX,
    EPS_ROP_MAX,
    GATE_BLOCKED,
    GATE_FAIL,
    GATE_PASS,
    GATE_UNRESOLVED,
    GILBERT_ROP_RAD_3_1,
    STATUS_CERTIFIED_SMOOTH,
    STATUS_NEAR_IDEAL_CAND,
    STATUS_RELAXED,
    STATUS_SEED,
    STATUS_STRICT,
    STATUS_TOPOLOGY_UNVERIFIED,
)


def _verdict(value: float | None, limit: float | None, *, tested: bool, blocked: bool = False) -> dict[str, Any]:
    if blocked:
        return {"value": value, "limit": limit, "status": GATE_BLOCKED, "tested": False}
    if not tested or value is None or (isinstance(value, float) and not math.isfinite(value)):
        return {"value": value, "limit": limit, "status": GATE_UNRESOLVED, "tested": False}
    assert limit is not None
    ok = value <= limit
    return {
        "value": value,
        "limit": limit,
        "status": GATE_PASS if ok else GATE_FAIL,
        "tested": True,
    }


def relative_excess(value: float, reference: float) -> float:
    return (value - reference) / abs(reference)


def relative_spread(values: list[float]) -> float | None:
    usable = [v for v in values if v is not None and math.isfinite(v) and v > 0]
    if len(usable) < 2:
        return None
    lo, hi = min(usable), max(usable)
    return (hi - lo) / lo


def evaluate_geometry_gates(
    *,
    chi_kkt: float | None,
    rop_rad: float | None,
    rop_reference: float = GILBERT_ROP_RAD_3_1,
    multistart_rops: list[float] | None = None,
    rop_600: float | None = None,
    rop_1200: float | None = None,
    edge_ratio: float | None = None,
    edge_cv: float | None = None,
    topology_ok: bool | None = None,
    thickness_feasible: bool | None = None,
    contact_converged: bool | None = None,
    smooth_ub_available: bool = False,
    resolution_gate_blocked: bool = False,
    multistart_blocked: bool = False,
) -> dict[str, Any]:
    eps_rop = None
    if rop_rad is not None and rop_reference > 0:
        eps_rop = abs(relative_excess(rop_rad, rop_reference))

    eps_ms = relative_spread(list(multistart_rops or []))
    eps_res = None
    if (
        rop_600 is not None
        and rop_1200 is not None
        and math.isfinite(rop_600)
        and math.isfinite(rop_1200)
        and abs(rop_1200) > 0
    ):
        # Canon fallback uses denominator Rop_1200
        eps_res = abs(rop_1200 - rop_600) / abs(rop_1200)

    checks = {
        "chi_KKT": _verdict(chi_kkt, CHI_KKT_MAX, tested=chi_kkt is not None),
        "eps_Rop": _verdict(eps_rop, EPS_ROP_MAX, tested=eps_rop is not None),
        "eps_multistart": _verdict(
            eps_ms,
            EPS_MULTISTART_MAX,
            tested=eps_ms is not None and not multistart_blocked,
            blocked=multistart_blocked,
        ),
        "eps_600_to_1200": _verdict(
            eps_res,
            EPS_600_1200_MAX,
            tested=eps_res is not None and not resolution_gate_blocked,
            blocked=resolution_gate_blocked,
        ),
        "edge_max_over_edge_min": _verdict(edge_ratio, EDGE_RATIO_MAX, tested=edge_ratio is not None),
        "CV_edge_length": _verdict(edge_cv, EDGE_CV_MAX, tested=edge_cv is not None),
        "topology_chirality": {
            "value": topology_ok,
            "status": (
                GATE_UNRESOLVED
                if topology_ok is None
                else (GATE_PASS if topology_ok else GATE_FAIL)
            ),
            "tested": topology_ok is not None,
        },
        "thickness_feasibility": {
            "value": thickness_feasible,
            "status": (
                GATE_UNRESOLVED
                if thickness_feasible is None
                else (GATE_PASS if thickness_feasible else GATE_FAIL)
            ),
            "tested": thickness_feasible is not None,
        },
        "contact_map_convergence": {
            "value": contact_converged,
            "status": (
                GATE_UNRESOLVED
                if contact_converged is None
                else (GATE_PASS if contact_converged else GATE_FAIL)
            ),
            "tested": contact_converged is not None,
        },
        "smooth_upper_bound": {
            "value": None,
            "status": GATE_PASS if smooth_ub_available else GATE_BLOCKED,
            "tested": smooth_ub_available,
            "note": "Validated C1,1 reconstruction with error bounds required",
        },
    }

    scalar = [
        checks["chi_KKT"],
        checks["eps_Rop"],
        checks["eps_multistart"],
        checks["eps_600_to_1200"],
        checks["edge_max_over_edge_min"],
        checks["CV_edge_length"],
    ]
    all_scalar_pass = all(c["status"] == GATE_PASS for c in scalar)
    return {
        "checks": checks,
        "all_strict_scalar_gates_pass": all_scalar_pass,
        "eps_Rop": eps_rop,
        "eps_multistart": eps_ms,
        "eps_600_to_1200": eps_res,
        "rop_reference": rop_reference,
    }


def assign_status(
    *,
    topology_ok: bool | None,
    residual_converged: bool,
    chi_kkt: float | None,
    gate_result: dict[str, Any],
    has_contact_set: bool,
    smooth_certified: bool = False,
    is_seed_only: bool = False,
) -> tuple[str, str]:
    if is_seed_only:
        return STATUS_SEED, "Analytic seed only; Ridgerunner gates not applied."

    if topology_ok is False:
        return (
            STATUS_TOPOLOGY_UNVERIFIED,
            "Topology/chirality gate failed or inconsistent; automatic promotion halted.",
        )

    checks = gate_result.get("checks") or {}
    chi_row = checks.get("chi_KKT") or {}
    chi_ok = chi_row.get("status") == GATE_PASS
    strict_scalar = bool(gate_result.get("all_strict_scalar_gates_pass"))
    topo_ok = (checks.get("topology_chirality") or {}).get("status") == GATE_PASS
    thi_ok = (checks.get("thickness_feasibility") or {}).get("status") == GATE_PASS
    contact_ok = (checks.get("contact_map_convergence") or {}).get("status") == GATE_PASS
    smooth_ok = (checks.get("smooth_upper_bound") or {}).get("status") == GATE_PASS

    if smooth_certified and smooth_ok and strict_scalar and topo_ok and thi_ok:
        return (
            STATUS_CERTIFIED_SMOOTH,
            "Validated smooth reconstruction upper bound with all strict gates passed.",
        )

    if strict_scalar and residual_converged and chi_ok and topo_ok and thi_ok and contact_ok:
        return (
            STATUS_STRICT,
            "All strict-near-ideal scalar gates passed with topology, thickness feasibility, "
            "and contact-map convergence. Smooth upper-bound certification remains unavailable "
            "without a validated reconstruction procedure.",
        )

    if residual_converged and chi_ok and has_contact_set:
        failed = [
            k
            for k, v in checks.items()
            if v.get("tested") and v.get("status") == GATE_FAIL
        ]
        unresolved = [
            k
            for k, v in checks.items()
            if v.get("status") in (GATE_UNRESOLVED, GATE_BLOCKED)
        ]
        return (
            STATUS_NEAR_IDEAL_CAND,
            "Residual met chi_KKT ≤ 5e-3 with an active contact set, but strict certification "
            f"is incomplete (fail={failed or 'none'}; unresolved/blocked={unresolved or 'none'}).",
        )

    if residual_converged or (chi_kkt is not None and math.isfinite(chi_kkt)):
        return (
            STATUS_RELAXED,
            "Ridgerunner-relaxed polygon exists, but residual and/or independent gates "
            "do not support a higher status.",
        )

    return STATUS_SEED, "No successful Ridgerunner relaxation recorded."
