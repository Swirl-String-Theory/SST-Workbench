"""True thickness Thi_p = min(MinRad, DCSD/2) with lambda=1.

Method B independent DCSD search (v034 provenance). Octrope native used when available.
Vertex nearest-neighbour proxy is retained only as a negative control.
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from ruban_research_v042.hashutil import sha256_array
from ruban_research_v042.paths import NATIVE
from ruban_research_v042.thickness.minrad import min_minrad, turning_angle

LAMBDA_STIFFNESS = 1.0
NATIVE_EXE = NATIVE / "octrope_thickness.exe"


def analytical_thickness_upper_bound(R0: float, B0: float) -> float:
    """Thi <= R0 * min(B0, 1-B0) for the continuous Ruban family."""
    b = float(B0)
    return float(R0) * min(b, 1.0 - b)


def polygonal_thickness_proxy_negative_control(pts: np.ndarray) -> float:
    """Historical nearest-vertex half-distance — banned from feasibility."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    dmin = float("inf")
    for i in range(n):
        for j in range(i + 2, n if i > 0 else n - 1):
            if i == 0 and j == n - 1:
                continue
            d = float(np.linalg.norm(p[i] - p[j]))
            if d < dmin:
                dmin = d
    return 0.5 * dmin if math.isfinite(dmin) else float("nan")


def pi_count_for(pts: np.ndarray) -> int:
    n = len(pts)
    max_turn = 0.0
    for i in range(n):
        e_m = pts[i] - pts[(i - 1) % n]
        e_p = pts[(i + 1) % n] - pts[i]
        if float(np.linalg.norm(e_m)) < 1e-15 or float(np.linalg.norm(e_p)) < 1e-15:
            continue
        max_turn = max(max_turn, turning_angle(e_m, e_p))
    if max_turn <= 1e-15:
        return max(2, n // 4)
    return max(2, int(math.floor(math.pi / max_turn)))


def _segment_distance_batch(
    p0: np.ndarray, p1: np.ndarray, q0: np.ndarray, q1: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    d1 = p1 - p0
    d2 = q1 - q0
    d12 = q0 - p0
    d1d1 = np.sum(d1 * d1, axis=1)
    d2d2 = np.sum(d2 * d2, axis=1)
    r = np.sum(d1 * d2, axis=1)
    s1 = np.sum(d1 * d12, axis=1)
    s2 = np.sum(d2 * d12, axis=1)
    denom = d1d1 * d2d2 - r * r
    parallel = denom <= 1e-10 * np.maximum(d1d1 * d2d2, 1e-30)
    safe = np.where(parallel, 1.0, denom)
    s = np.where(parallel, 0.0, (s1 * d2d2 - s2 * r) / safe)
    s = np.clip(s, 0.0, 1.0)
    t = (s * r - s2) / np.maximum(d2d2, 1e-30)
    hi = t > 1.0
    lo = t < 0.0
    t = np.where(hi, 1.0, np.where(lo, 0.0, t))
    s = np.where(hi | lo, (t * r + s1) / np.maximum(d1d1, 1e-30), s)
    s = np.clip(s, 0.0, 1.0)
    diff = s[:, None] * d1 - t[:, None] * d2 - d12
    dist = np.linalg.norm(diff, axis=1)
    return s, t, dist


def _wedge_ok(v0: np.ndarray, v1: np.ndarray, v2: np.ndarray, far: np.ndarray) -> np.ndarray:
    slab = v2 - v1
    ramp = v0 - v1
    far_end = far - v1
    slab_n = np.linalg.norm(slab, axis=1)
    ramp_n = np.linalg.norm(ramp, axis=1)
    d_slab = np.sum(slab * far_end, axis=1) / np.maximum(slab_n, 1e-30)
    d_ramp = np.sum(ramp * far_end, axis=1) / np.maximum(ramp_n, 1e-30)
    return (d_slab <= 0.0) & (d_ramp <= 0.0)


def critical_self_distance(pts: np.ndarray) -> dict[str, Any]:
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    count = pi_count_for(p)
    ii, jj = np.triu_indices(n, k=1)
    sep = jj - ii
    mask = (sep >= count) & (sep <= n - count)
    ii, jj = ii[mask], jj[mask]
    if len(ii) == 0:
        return {"search_complete": False, "min_critical_distance": None, "pi_count": count}
    s, t, dist = _segment_distance_batch(p[ii], p[(ii + 1) % n], p[jj], p[(jj + 1) % n])
    tol = 1e-9
    s_end = s >= 1.0 - tol
    t_end = t >= 1.0 - tol
    s_start = s <= tol
    t_start = t <= tol
    far_j = (1.0 - t)[:, None] * p[jj] + t[:, None] * p[(jj + 1) % n]
    far_i = (1.0 - s)[:, None] * p[ii] + s[:, None] * p[(ii + 1) % n]
    w_i = _wedge_ok(p[(ii - 1) % n], p[ii], p[(ii + 1) % n], far_j)
    w_j = _wedge_ok(p[(jj - 1) % n], p[jj], p[(jj + 1) % n], far_j * 0 + far_i)
    # fix far_i wedge at j
    w_j = _wedge_ok(p[(jj - 1) % n], p[jj], p[(jj + 1) % n], far_i)
    accept = (~s_end) & (~t_end)
    accept &= np.where(s_start, w_i, True)
    accept &= np.where(t_start, w_j, True)
    if not np.any(accept):
        return {
            "search_complete": True,
            "pi_count": count,
            "n_pairs_tested": int(len(ii)),
            "n_critical": 0,
            "min_critical_distance": None,
        }
    chosen = np.flatnonzero(accept)
    k = chosen[int(np.argmin(dist[accept]))]
    return {
        "search_complete": True,
        "pi_count": int(count),
        "n_pairs_tested": int(len(ii)),
        "n_critical": int(accept.sum()),
        "min_critical_distance": float(dist[k]),
        "lead_vert_a": int(ii[k]),
        "lead_vert_b": int(jj[k]),
        "s": float(s[k]),
        "t": float(t[k]),
    }


def method_b_thickness(pts: np.ndarray, *, lambda_stiffness: float = LAMBDA_STIFFNESS) -> dict[str, Any]:
    radius = min_minrad(pts)
    search = critical_self_distance(pts)
    dcsd = search.get("min_critical_distance")
    half = None if dcsd is None else 0.5 * float(dcsd)
    minrad_term = None if radius is None else float(radius) / float(lambda_stiffness)
    if not search.get("search_complete") or half is None:
        return {
            "Thi_p": None,
            "MinRad": radius,
            "DCSD": dcsd,
            "DCSD_over_2": half,
            "limiting": "UNRESOLVED",
            "source": "method_b",
            "search": search,
            "lambda": float(lambda_stiffness),
        }
    pieces = [v for v in (minrad_term, half) if v is not None and math.isfinite(v)]
    thi = float(min(pieces)) if pieces else None
    if thi is None:
        limiting = "UNRESOLVED"
    elif minrad_term is not None and half is not None and abs(minrad_term - half) <= 1e-8:
        limiting = "both"
    elif minrad_term is not None and thi == minrad_term:
        limiting = "MinRad"
    else:
        limiting = "self_distance"
    return {
        "Thi_p": thi,
        "MinRad": radius,
        "DCSD": float(dcsd),
        "DCSD_over_2": half,
        "limiting": limiting,
        "source": "method_b",
        "search": {k: v for k, v in search.items() if k != "raw_min_distance_among_tested"},
        "lambda": float(lambda_stiffness),
        "definition": "Thi_p=min(MinRad/lambda, DCSD/2)",
        "geometry_hash": sha256_array(pts),
    }


def _run_native(pts: np.ndarray, *, lambda_stiffness: float = LAMBDA_STIFFNESS) -> dict[str, Any] | None:
    if not NATIVE_EXE.is_file():
        return None
    tmp = NATIVE_EXE.parent / "_tmp_thickness_v042.xyz"
    lines = [f"{n:.17g}" for n in pts.reshape(-1)]
    # write as N lines of x y z
    with tmp.open("w", encoding="utf-8") as f:
        for row in pts:
            f.write(f"{row[0]:.17g} {row[1]:.17g} {row[2]:.17g}\n")
    try:
        proc = subprocess.run(
            [str(NATIVE_EXE), str(tmp), f"{lambda_stiffness:.17g}"],
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "error": str(exc)}
    finally:
        if tmp.is_file():
            tmp.unlink()
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"available": False, "returncode": proc.returncode, "stderr": (proc.stderr or "")[-500:]}
    try:
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError:
        return {"available": False, "stdout": proc.stdout[-500:]}
    payload["available"] = True
    payload["source"] = "octrope_native"
    return payload


def measure_true_thickness(pts: np.ndarray, *, prefer_native: bool = True) -> dict[str, Any]:
    """Primary thickness for feasibility / RE. Never returns vertex proxy as Thi_p."""
    mb = method_b_thickness(pts, lambda_stiffness=LAMBDA_STIFFNESS)
    native = _run_native(pts) if prefer_native else None
    out = {
        "method_b": mb,
        "octrope_native": native,
        "Thi_p": mb.get("Thi_p"),
        "MinRad": mb.get("MinRad"),
        "DCSD": mb.get("DCSD"),
        "source": "method_b",
        "proxy_negative_control": polygonal_thickness_proxy_negative_control(pts),
        "geometry_hash": sha256_array(pts),
        "Ng": len(pts),
    }
    if native and native.get("available"):
        # Prefer agreement; if native reports Thi, record it
        thi_n = native.get("Thi") or native.get("thickness") or native.get("Thi_full")
        if thi_n is not None and mb.get("Thi_p") is not None:
            out["native_Thi"] = float(thi_n)
            out["abs_disagree"] = abs(float(thi_n) - float(mb["Thi_p"]))
        if mb.get("Thi_p") is None and thi_n is not None:
            out["Thi_p"] = float(thi_n)
            out["source"] = "octrope_native"
    return out
