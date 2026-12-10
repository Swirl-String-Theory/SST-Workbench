"""Corrected polygonal MinRad (v0.3.3). Do not import v031 minrad.

theta -> 0  => R -> +inf (straight)
theta -> pi => R -> 0     (cusp / antiparallel)
Uses R = (ell/2) * cot(theta/2) for numerical stability away from limits.
"""

from __future__ import annotations

from typing import Any, Literal

import numpy as np

Branch = Literal["minus", "plus"]


def turning_angle(e_minus: np.ndarray, e_plus: np.ndarray) -> float:
    cross = np.cross(e_minus, e_plus)
    return float(np.arctan2(np.linalg.norm(cross), np.dot(e_minus, e_plus)))


def minrad_branches_at(pts: np.ndarray, vertex: int) -> dict[str, Any]:
    n = len(pts)
    i = int(vertex) % n
    im = (i - 1) % n
    ip = (i + 1) % n
    e_m = pts[i] - pts[im]
    e_p = pts[ip] - pts[i]
    ell_m = float(np.linalg.norm(e_m))
    ell_p = float(np.linalg.norm(e_p))
    out: dict[str, Any] = {
        "vertex": i,
        "ell_minus": ell_m,
        "ell_plus": ell_p,
        "e_minus": e_m,
        "e_plus": e_p,
        "theta": None,
        "dot_unit": None,
        "R_minus": float("inf"),
        "R_plus": float("inf"),
        "MinRad": float("inf"),
        "degenerate": False,
        "near_straight": False,
        "near_cusp": False,
        "near_colinear": False,  # legacy alias; prefer near_straight/near_cusp
    }
    if ell_m < 1e-15 or ell_p < 1e-15:
        out["degenerate"] = True
        out["R_minus"] = 0.0
        out["R_plus"] = 0.0
        out["MinRad"] = 0.0
        return out
    theta = turning_angle(e_m, e_p)
    out["theta"] = theta
    out["dot_unit"] = float(np.dot(e_m, e_p) / (ell_m * ell_p))

    # Nearly parallel same direction: theta ~ 0 => R -> +inf
    if abs(theta) < 1e-12:
        out["near_straight"] = True
        out["near_colinear"] = True
        out["R_minus"] = float("inf")
        out["R_plus"] = float("inf")
        out["MinRad"] = float("inf")
        return out

    # Nearly antiparallel: theta ~ pi => R -> 0 (cusp)
    if abs(abs(theta) - np.pi) < 1e-12:
        out["near_cusp"] = True
        out["near_colinear"] = True
        out["R_minus"] = 0.0
        out["R_plus"] = 0.0
        out["MinRad"] = 0.0
        return out

    # R = (ell/2) cot(theta/2)
    half = 0.5 * theta
    # cot = cos/sin; avoid tan singularity near 0 (already handled)
    s = float(np.sin(half))
    c = float(np.cos(half))
    if abs(s) < 1e-30:
        out["near_straight"] = True
        out["near_colinear"] = True
        return out
    cot_half = c / s
    r_m = 0.5 * ell_m * cot_half
    r_p = 0.5 * ell_p * cot_half
    # Guard negative radii from numerical wrap (should not happen for theta in (0,pi))
    if r_m < 0 or r_p < 0:
        out["near_cusp"] = True
        out["R_minus"] = 0.0
        out["R_plus"] = 0.0
        out["MinRad"] = 0.0
        return out
    out["R_minus"] = float(r_m)
    out["R_plus"] = float(r_p)
    out["MinRad"] = float(min(r_m, r_p))
    out["cot_half"] = cot_half
    return out


def select_active_branch(
    info: dict[str, Any],
    reported_mr: float | None = None,
    *,
    tol: float = 1e-5,
) -> Branch | None:
    if info.get("degenerate"):
        return None
    if info.get("near_straight") and not info.get("near_cusp"):
        return None
    r_m = float(info["R_minus"])
    r_p = float(info["R_plus"])
    if reported_mr is not None and np.isfinite(reported_mr):
        dm = abs(r_m - float(reported_mr))
        dp = abs(r_p - float(reported_mr))
        return "minus" if dm <= dp else "plus"
    if abs(r_m - r_p) <= 1e-14:
        return None
    return "minus" if r_m < r_p else "plus"


def minrad_value(pts: np.ndarray, vertex: int, branch: Branch) -> float:
    info = minrad_branches_at(pts, vertex)
    if info.get("degenerate"):
        return 0.0
    if info.get("near_straight") and not info.get("near_cusp"):
        return float("inf")
    return float(info["R_minus"] if branch == "minus" else info["R_plus"])


def minrad_gradient_analytical(
    pts: np.ndarray, vertex: int, branch: Branch
) -> np.ndarray:
    """Same Maple formulas as ridgerunner compute_minrad_gradient (unnormalized)."""
    n = len(pts)
    i = int(vertex) % n
    im = (i - 1) % n
    ip = (i + 1) % n
    g = np.zeros_like(pts)
    prev_side = pts[i] - pts[im]
    this_side = pts[ip] - pts[i]
    prev_len = float(np.linalg.norm(prev_side))
    this_len = float(np.linalg.norm(this_side))
    if prev_len < 1e-15 or this_len < 1e-15:
        return g
    B = this_side
    A = -prev_side
    bmag = this_len
    amag = prev_len
    cosang = float(
        np.clip(np.dot(prev_side, this_side) / (prev_len * this_len), -1.0, 1.0)
    )
    angle = float(np.arccos(cosang))
    if angle < 1e-12:
        return g
    if angle > (np.pi - 1e-12):
        # Cusp: gradient of R~0 is ill-conditioned; return zero and mark via caller.
        return g
    N = np.cross(B, A)
    nn = float(np.linalg.norm(N))
    if nn < 1e-15:
        return g
    N = N / nn
    if branch == "plus":
        kappa = -bmag / (2.0 - 2.0 * np.cos(angle))
        Lconst = 1.0 / (2.0 * np.tan(angle / 2.0) * bmag)
        fancy_L = Lconst * B
        fancy_M = (kappa / (amag * amag)) * np.cross(A, N)
        fancy_N = (kappa / (bmag * bmag)) * np.cross(N, B)
        As = fancy_M
        Bs = -fancy_M - fancy_N - fancy_L
        Cs = fancy_N + fancy_L
    else:
        kappa = -amag / (2.0 - 2.0 * np.cos(angle))
        Lconst = 1.0 / (2.0 * np.tan(angle / 2.0) * amag)
        fancy_L = Lconst * A
        fancy_M = (kappa / (amag * amag)) * np.cross(A, N)
        fancy_N = (kappa / (bmag * bmag)) * np.cross(N, B)
        As = fancy_M + fancy_L
        Bs = -fancy_M - fancy_N - fancy_L
        Cs = fancy_N
    g[im] = As
    g[i] = Bs
    g[ip] = Cs
    return g


def minrad_gradient_fd(
    pts: np.ndarray, vertex: int, branch: Branch, *, eps: float = 1e-7
) -> np.ndarray:
    g = np.zeros_like(pts)
    n = len(pts)
    i = int(vertex) % n
    for neigh in ((i - 1) % n, i, (i + 1) % n):
        for k in range(3):
            pp = pts.copy()
            pm = pts.copy()
            pp[neigh, k] += eps
            pm[neigh, k] -= eps
            g[neigh, k] = (
                minrad_value(pp, i, branch) - minrad_value(pm, i, branch)
            ) / (2.0 * eps)
    return g


def verify_minrad_gradient(
    pts: np.ndarray,
    vertex: int,
    branch: Branch,
    *,
    eps_list: tuple[float, ...] = (1e-5, 1e-6, 1e-7, 1e-8),
    rel_tol: float = 1e-5,
    abs_tol: float = 1e-7,
) -> dict[str, Any]:
    analytic = minrad_gradient_analytical(pts, vertex, branch)
    an = float(np.linalg.norm(analytic))
    rows = []
    best = None
    for eps in eps_list:
        fd = minrad_gradient_fd(pts, vertex, branch, eps=eps)
        dn = float(np.linalg.norm(analytic - fd))
        rel = dn / an if an > 1e-30 else dn
        ok = (dn <= abs_tol) or (rel <= rel_tol)
        row = {"eps": eps, "abs_err": dn, "rel_err": rel, "ok": bool(ok)}
        rows.append(row)
        if best is None or dn < best["abs_err"]:
            best = row
    return {
        "vertex": int(vertex),
        "branch": branch,
        "analytic_norm": an,
        "value": minrad_value(pts, vertex, branch),
        "checks": rows,
        "best": best,
        "ok": bool(best and best["ok"]),
    }


def active_kink_columns(
    pts: np.ndarray,
    kinks: list[dict[str, Any]],
    *,
    a_target: float = 0.5,
    mr_match_tol: float = 1e-4,
    normalize_columns: bool = False,
) -> tuple[np.ndarray, list[float], list[dict[str, Any]]]:
    cols: list[np.ndarray] = []
    native_lams: list[float] = []
    meta: list[dict[str, Any]] = []
    for k in kinks:
        i = int(k["vertex"])
        info = minrad_branches_at(pts, i)
        if info.get("degenerate") or (
            info.get("near_straight") and not info.get("near_cusp")
        ):
            continue
        reported = float(k.get("mr", float("nan")))
        dm = abs(float(info["R_minus"]) - reported)
        dp = abs(float(info["R_plus"]) - reported)
        br: Branch = "minus" if dm <= dp else "plus"
        col = minrad_gradient_analytical(pts, i, br).reshape(-1)
        if normalize_columns:
            cn = float(np.linalg.norm(col))
            if cn > 1e-30:
                col = col / cn
        cols.append(col)
        native_lams.append(float(k.get("multiplier_native") or k.get("compression") or 0.0))
        meta.append(
            {
                "vertex": i,
                "branch": br,
                "R_minus": info["R_minus"],
                "R_plus": info["R_plus"],
                "mr_reported": reported,
                "R_branch": float(info["R_minus"] if br == "minus" else info["R_plus"]),
                "h": float((info["R_minus"] if br == "minus" else info["R_plus"]) - a_target),
                "multiplier_native": native_lams[-1],
                "match_err": float(dm if br == "minus" else dp),
            }
        )
    if not cols:
        return np.zeros((3 * len(pts), 0)), [], []
    return np.column_stack(cols), native_lams, meta


def detect_active_minrad(
    pts: np.ndarray,
    *,
    a_target: float = 0.5,
    cutoff: float | None = None,
    eps_active: float = 1e-4,
) -> list[dict[str, Any]]:
    cut = float(a_target if cutoff is None else cutoff)
    found: list[dict[str, Any]] = []
    for i in range(len(pts)):
        info = minrad_branches_at(pts, i)
        if info.get("degenerate"):
            # Cusp/zero-edge: treat as violated curvature if R=0 <= cut
            if float(info.get("MinRad", 0.0)) <= cut + eps_active:
                found.append(
                    {
                        "component": 0,
                        "vertex": i,
                        "branch": "minus",
                        "mr": float(info["MinRad"]),
                        "h": float(info["MinRad"]) - a_target,
                        "compression": 0.0,
                        "multiplier_native": 0.0,
                        "near_cusp": True,
                    }
                )
            continue
        if info.get("near_straight") and not info.get("near_cusp"):
            continue
        for br, key in (("minus", "R_minus"), ("plus", "R_plus")):
            r = float(info[key])
            if r <= cut + eps_active:
                found.append(
                    {
                        "component": 0,
                        "vertex": i,
                        "branch": br,
                        "mr": r,
                        "h": r - a_target,
                        "compression": 0.0,
                        "multiplier_native": 0.0,
                    }
                )
    return found
