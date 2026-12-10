#!/usr/bin/env python3
"""Gate metrics and status labels for Ruban R0154 Stage-1 geometry certification.

Prompt thresholds (SST Canon v0.8.36 strict-near-ideal profile — project
acceptance thresholds, not laws of nature):

  chi_KKT          <= 5e-3
  eps_Rop          <= 5e-4
  eps_multistart   <= 2e-4
  eps_600_to_1200  <= 2e-4
  ell_max / ell_min <= 1.02
  CV(ell)          <= 5e-3

Status ladder (exactly one):
  seed < relaxed candidate < near-ideal candidate < strict near-ideal
  < certified smooth upper bound

chi_KKT is identified with Ridgerunner's projected force residual.
Rop_rad uses the radius convention: Rop_rad = L / a with a = tube_radius
(equivalent to L / thickness in octrope/Ridgerunner). With D = 2a = 1
(a = 0.5), L ≈ 16.37 and Rop_rad ≈ 32.74 for the ideal trefoil.
"""

from __future__ import annotations

import math
from typing import Any

# Acceptance thresholds from the certification prompt.
CHI_KKT_MAX = 5.0e-3
EPS_ROP_MAX = 5.0e-4
EPS_MULTISTART_MAX = 2.0e-4
EPS_RES_CONV_MAX = 2.0e-4
ELL_RATIO_MAX = 1.02
ELL_CV_MAX = 5.0e-3

# Gilbert reference for 3_1 under radius convention (Rop_rad = L/a).
GILBERT_ROP_RAD_3_1 = 32.743
# Length at unit diameter D=1 (a=0.5): L = Rop_rad * a.
GILBERT_L_DIAM_3_1 = GILBERT_ROP_RAD_3_1 * 0.5  # ≈ 16.3715

STATUS_SEED = "seed"
STATUS_RELAXED = "relaxed candidate"
STATUS_NEAR_IDEAL_CAND = "near-ideal candidate"
STATUS_STRICT = "strict near-ideal"
STATUS_CERTIFIED = "certified smooth upper bound"

STATUS_ORDER = (
    STATUS_SEED,
    STATUS_RELAXED,
    STATUS_NEAR_IDEAL_CAND,
    STATUS_STRICT,
    STATUS_CERTIFIED,
)


def ropelength(length: float, tube_radius: float) -> float:
    """Rop_rad = L / a with a = tube_radius (octrope/Ridgerunner convention)."""
    if tube_radius <= 0:
        raise ValueError(f"tube_radius must be > 0, got {tube_radius}")
    return length / tube_radius


def relative_excess(value: float, reference: float) -> float:
    if reference == 0:
        raise ValueError("reference must be nonzero")
    return (value - reference) / abs(reference)


def relative_spread(values: list[float]) -> float | None:
    """(max - min) / min over positive values; None if <2 usable values."""
    usable = [v for v in values if v is not None and math.isfinite(v) and v > 0]
    if len(usable) < 2:
        return None
    lo = min(usable)
    hi = max(usable)
    return (hi - lo) / lo


def edge_length_stats(points: list[tuple[float, float, float]]) -> dict[str, float]:
    n = len(points)
    if n < 3:
        raise ValueError("need at least 3 points")
    lengths = []
    for i in range(n):
        a = points[i]
        b = points[(i + 1) % n]
        lengths.append(
            math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)
        )
    mean = sum(lengths) / n
    var = sum((L - mean) ** 2 for L in lengths) / n
    std = math.sqrt(var)
    mn = min(lengths)
    mx = max(lengths)
    return {
        "ell_min": mn,
        "ell_max": mx,
        "ell_mean": mean,
        "ell_ratio": mx / mn if mn > 0 else float("inf"),
        "ell_cv": std / mean if abs(mean) > 1e-30 else float("inf"),
        "length": float(sum(lengths)),
    }


def evaluate_gates(
    *,
    chi_kkt: float | None,
    rop: float | None,
    rop_reference: float | None = GILBERT_ROP_RAD_3_1,
    multistart_rops: list[float] | None = None,
    rop_600: float | None = None,
    rop_1200: float | None = None,
    ell_ratio: float | None = None,
    ell_cv: float | None = None,
) -> dict[str, Any]:
    """Evaluate certification gates; never weakens thresholds after the fact."""
    checks: dict[str, Any] = {}

    def _gate(name: str, value: float | None, limit: float, *, lower_is_better: bool = True) -> bool:
        if value is None or not math.isfinite(value):
            checks[name] = {
                "value": value,
                "limit": limit,
                "pass": False,
                "tested": False,
            }
            return False
        ok = value <= limit if lower_is_better else value >= limit
        checks[name] = {
            "value": value,
            "limit": limit,
            "pass": bool(ok),
            "tested": True,
        }
        return bool(ok)

    chi_ok = _gate("chi_KKT", chi_kkt, CHI_KKT_MAX)

    eps_rop = None
    if rop is not None and rop_reference is not None and rop_reference > 0:
        eps_rop = relative_excess(rop, rop_reference)
    eps_rop_ok = _gate("eps_Rop", eps_rop, EPS_ROP_MAX)

    eps_ms = relative_spread(list(multistart_rops or []))
    eps_ms_ok = _gate("eps_multistart", eps_ms, EPS_MULTISTART_MAX)

    eps_res = None
    if (
        rop_600 is not None
        and rop_1200 is not None
        and math.isfinite(rop_600)
        and math.isfinite(rop_1200)
        and rop_600 > 0
    ):
        eps_res = abs(rop_1200 - rop_600) / rop_600
    eps_res_ok = _gate("eps_600_to_1200", eps_res, EPS_RES_CONV_MAX)

    ratio_ok = _gate("ell_max_over_ell_min", ell_ratio, ELL_RATIO_MAX)
    cv_ok = _gate("CV_ell", ell_cv, ELL_CV_MAX)

    all_strict = all(
        [
            chi_ok,
            eps_rop_ok,
            eps_ms_ok,
            eps_res_ok,
            ratio_ok,
            cv_ok,
        ]
    )
    return {
        "checks": checks,
        "all_strict_gates_pass": all_strict,
        "eps_Rop": eps_rop,
        "eps_multistart": eps_ms,
        "eps_600_to_1200": eps_res,
        "rop_reference": rop_reference,
    }


def assign_status(
    *,
    is_seed_only: bool = False,
    residual_converged: bool = False,
    chi_kkt: float | None = None,
    gate_result: dict[str, Any] | None = None,
    has_contact_set: bool = False,
) -> tuple[str, str]:
    """Return (status_label, one-paragraph justification). Never promotes above evidence."""
    if is_seed_only:
        return (
            STATUS_SEED,
            "Analytic Ruban T(2,3) B0=0.154 seed only; Ridgerunner gates not applied.",
        )

    gates = gate_result or {}
    checks = gates.get("checks") or {}
    chi_ok = bool((checks.get("chi_KKT") or {}).get("pass"))
    strict_all = bool(gates.get("all_strict_gates_pass"))

    if strict_all and residual_converged and chi_ok:
        # Prompt ladder top rung requires stronger independent smoothness proof;
        # this pipeline never auto-assigns the certified smooth upper bound.
        return (
            STATUS_STRICT,
            "All strict-near-ideal numeric gates passed under the declared thickness "
            "convention, including residual, ropelength excess vs Gilbert 3_1, "
            "multi-start spread, 600→1200 resolution delta, and edge uniformity. "
            "The top ladder label 'certified smooth upper bound' is reserved for "
            "independent smooth certification and is not assigned by this Stage-1 "
            "polygon pipeline.",
        )

    near_cand = residual_converged and chi_ok and has_contact_set
    if near_cand:
        failed = [
            name
            for name, row in checks.items()
            if row.get("tested") and not row.get("pass")
        ]
        why = ", ".join(failed) if failed else "incomplete independent evidence"
        return (
            STATUS_NEAR_IDEAL_CAND,
            "Ridgerunner residual met the chi_KKT ≤ 5e-3 gate with an active contact "
            f"set, but strict-near-ideal certification is incomplete ({why}).",
        )

    if residual_converged or (chi_kkt is not None and math.isfinite(chi_kkt)):
        return (
            STATUS_RELAXED,
            "A Ridgerunner-relaxed polygon exists, but the residual and/or "
            "strict-near-ideal gate set does not support a higher status label.",
        )

    return (
        STATUS_SEED,
        "No successful Ridgerunner relaxation recorded; geometry remains at seed status.",
    )
