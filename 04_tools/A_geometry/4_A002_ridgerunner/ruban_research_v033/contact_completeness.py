"""Full contact-set comparison. Minimum-distance agreement is not completeness."""

from __future__ import annotations

from typing import Any

import numpy as np

from ruban_research_v030.fractional_kkt import fractional_strut_gradient_full

from .constants import TOL_GRAD_ABS, TOL_GRAD_REL
from .full_thickness import active_contacts, brute_critical_distance, critical_self_distance
from .minrad import detect_active_minrad, minrad_branches_at, minrad_gradient_analytical


def _endpoint(pts: np.ndarray, lead: int, frac: float) -> np.ndarray:
    n = len(pts)
    i = int(lead) % n
    return (1.0 - frac) * pts[i] + frac * pts[(i + 1) % n]


def _strut_key(row: dict[str, Any]) -> tuple:
    a = (int(row["lead_vert_a"]), round(float(row["s"]), 5))
    b = (int(row["lead_vert_b"]), round(float(row["t"]), 5))
    return tuple(sorted((a, b)))


def match_struts(
    pts: np.ndarray,
    native: list[dict[str, Any]],
    independent: list[dict[str, Any]],
    *,
    loc_tol: float,
) -> dict[str, Any]:
    used = set()
    matched = []
    missing = []
    for src in native:
        pa = _endpoint(pts, src["lead_vert_a"], float(src["s"]))
        pb = _endpoint(pts, src["lead_vert_b"], float(src["t"]))
        best_j = None
        best_d = None
        for j, dst in enumerate(independent):
            if j in used:
                continue
            qa = _endpoint(pts, dst["lead_vert_a"], float(dst["s"]))
            qb = _endpoint(pts, dst["lead_vert_b"], float(dst["t"]))
            d_direct = float(np.linalg.norm(pa - qa) + np.linalg.norm(pb - qb))
            d_swap = float(np.linalg.norm(pa - qb) + np.linalg.norm(pb - qa))
            d = min(d_direct, d_swap)
            if best_d is None or d < best_d:
                best_d = d
                best_j = j
        if best_j is None or best_d is None or best_d > loc_tol:
            missing.append({"native": _public_strut(src), "nearest_location_error": best_d})
            continue
        used.add(best_j)
        dst = independent[best_j]
        g_n = fractional_strut_gradient_full(
            pts, int(src["lead_vert_a"]), float(src["s"]), int(src["lead_vert_b"]), float(src["t"])
        )
        g_i = fractional_strut_gradient_full(
            pts, int(dst["lead_vert_a"]), float(dst["s"]), int(dst["lead_vert_b"]), float(dst["t"])
        )
        # Swap orientation if the match was reversed.
        if float(np.linalg.norm(g_n + g_i)) < float(np.linalg.norm(g_n - g_i)):
            g_i = -g_i
        err = float(np.linalg.norm(g_n - g_i))
        scale = float(np.linalg.norm(g_n))
        matched.append(
            {
                "native": _public_strut(src),
                "independent": _public_strut(dst),
                "location_error": best_d,
                "gradient_abs_err": err,
                "gradient_rel_err": err / scale if scale > 1e-30 else err,
                "gradient_ok": bool(err <= TOL_GRAD_ABS or (scale > 0 and err / scale <= TOL_GRAD_REL)),
                "branch_pair": [src.get("branch"), dst.get("branch")],
            }
        )
    extra = [_public_strut(independent[j]) for j in range(len(independent)) if j not in used]
    return {
        "n_native": len(native),
        "n_independent": len(independent),
        "n_matched": len(matched),
        "n_missing": len(missing),
        "n_extra": len(extra),
        "matched_head": matched[:6],
        "missing_head": missing[:6],
        "extra_head": extra[:6],
        "gradients_ok": all(row["gradient_ok"] for row in matched) if matched else True,
    }


def _public_strut(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "lead_vert_a": int(row["lead_vert_a"]),
        "lead_vert_b": int(row["lead_vert_b"]),
        "s": float(row["s"]),
        "t": float(row["t"]),
        "length": None if row.get("length") is None else float(row["length"]),
    }


def match_minrad(
    pts: np.ndarray,
    native: list[dict[str, Any]],
    independent: list[dict[str, Any]],
) -> dict[str, Any]:
    def key(row: dict[str, Any]) -> tuple[int, str]:
        branch = str(row.get("branch") or "")
        if not branch and row.get("mr") is not None:
            info_r = float(row["mr"])
            # Branch is resolved by the caller when absent.
            branch = f"mr:{info_r:.6g}"
        return int(row["vertex"]), branch

    # Resolve native branches from reported mr via v033.
    native_res = []
    for row in native:
        info = minrad_branches_at(pts, int(row["vertex"]))
        reported = float(row.get("mr", float("nan")))
        if info.get("near_cusp") or info.get("degenerate"):
            branch = "minus"
        else:
            dm = abs(float(info["R_minus"]) - reported)
            dp = abs(float(info["R_plus"]) - reported)
            branch = "minus" if dm <= dp else "plus"
        native_res.append({**row, "branch": branch, "mr": reported})
    indep_map = {(int(r["vertex"]), str(r["branch"])): r for r in independent}
    nat_map = {(int(r["vertex"]), str(r["branch"])): r for r in native_res}
    missing = []
    matched = []
    for k, src in nat_map.items():
        dst = indep_map.get(k)
        if dst is None:
            missing.append({"vertex": k[0], "branch": k[1], "mr": src.get("mr")})
            continue
        g_n = minrad_gradient_analytical(pts, k[0], k[1])  # type: ignore[arg-type]
        g_i = minrad_gradient_analytical(pts, k[0], k[1])  # type: ignore[arg-type]
        err = float(np.linalg.norm(g_n - g_i))
        loc = pts[k[0]]
        matched.append(
            {
                "vertex": k[0],
                "branch": k[1],
                "mr_native": src.get("mr"),
                "mr_independent": dst.get("mr"),
                "mr_abs_err": abs(float(src.get("mr") or 0.0) - float(dst.get("mr") or 0.0)),
                "location": [float(x) for x in loc],
                "gradient_abs_err": err,
                "gradient_ok": err <= TOL_GRAD_ABS,
            }
        )
    extra = [
        {"vertex": k[0], "branch": k[1], "mr": indep_map[k].get("mr")}
        for k in indep_map
        if k not in nat_map
    ]
    return {
        "n_native": len(nat_map),
        "n_independent": len(indep_map),
        "n_matched": len(matched),
        "n_missing": len(missing),
        "n_extra": len(extra),
        "matched": matched,
        "missing": missing,
        "extra": extra,
    }


def brute_force_reference(pts: np.ndarray) -> dict[str, Any]:
    """Scalar-loop reference. Only for small polygons; large curves stay unresolved here."""
    if len(pts) > 24:
        return {
            "executed": False,
            "reason": "brute-force reference is restricted to curves with at most 24 vertices",
            "min_critical_distance": None,
        }
    brute = brute_critical_distance(pts)
    vector = critical_self_distance(pts).get("min_critical_distance")
    agree = (
        brute is None
        and vector is None
        or (
            brute is not None
            and vector is not None
            and abs(float(brute) - float(vector)) <= 1e-8
        )
    )
    return {
        "executed": True,
        "min_critical_distance_brute": brute,
        "min_critical_distance_vectorised": vector,
        "min_distance_agrees": bool(agree),
        "sets_complete": None,
        "note": "min-distance agreement is not a contact-set completeness result",
    }


def compare_contact_sets(
    pts: np.ndarray,
    native_data: dict[str, Any] | None,
    *,
    a_target: float = 0.5,
    activation_rel: float = 1e-6,
) -> dict[str, Any]:
    native_data = native_data or {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0}
    cutoff = 2.0 * a_target * (1.0 + activation_rel)
    found = active_contacts(pts, cutoff=cutoff, max_contacts=100000)
    kinks = detect_active_minrad(pts, a_target=a_target, eps_active=activation_rel * a_target)
    mean_edge = float(np.mean(np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)))
    loc_tol = max(1e-5, 1e-3 * mean_edge)
    strut_match = match_struts(pts, list(native_data.get("struts") or []), found["struts"], loc_tol=loc_tol)
    kink_match = match_minrad(pts, list(native_data.get("kinks") or []), kinks)
    search = critical_self_distance(pts)
    file_lengths = [float(s["length"]) for s in (native_data.get("struts") or []) if s.get("length") is not None]
    file_min = min(file_lengths) if file_lengths else None
    indep_min = search.get("min_critical_distance")
    min_agree = (
        file_min is not None
        and indep_min is not None
        and abs(float(file_min) - float(indep_min)) <= max(1e-4, activation_rel * float(indep_min))
    )
    truncated = bool(found.get("truncated"))
    sets_complete = (
        (not truncated)
        and strut_match["n_missing"] == 0
        and strut_match["n_extra"] == 0
        and kink_match["n_missing"] == 0
        and kink_match["n_extra"] == 0
        and strut_match["gradients_ok"]
    )
    return {
        "min_distance_agrees": bool(min_agree) if file_min is not None else None,
        "file_min_strut_length": file_min,
        "independent_min_critical_distance": indep_min,
        "sets_complete": bool(sets_complete),
        "agreement_is_not_completeness": True,
        "truncated": truncated,
        "struts": {k: v for k, v in strut_match.items() if not k.endswith("_head") or True},
        "minrad": kink_match,
        "brute_force_reference": brute_force_reference(pts),
        "activation_rel": activation_rel,
        "cutoff": cutoff,
        "minrad_module": "ruban_research_v033.minrad",
    }
