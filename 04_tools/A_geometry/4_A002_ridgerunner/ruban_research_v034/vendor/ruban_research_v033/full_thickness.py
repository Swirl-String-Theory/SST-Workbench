"""Full polygonal thickness: octrope (Method A) and an independent DCSD search (Method B).

MinRad alone is never reported as Thi_full. If the self-distance search does not
complete, Thi_full is null and the status is UNRESOLVED.
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from ruban_cert_v020.geometry import write_xyz

from .constants import LAMBDA_STIFFNESS, TOL_NATIVE_INDEP_AGREE_ABS
from .minrad import minrad_branches_at, turning_angle
from .paths import NATIVE_THICKNESS_EXE as NATIVE_EXE
from .records import last_logfile_value


def min_minrad(pts: np.ndarray) -> float | None:
    """Cusp and zero-edge vertices limit thickness. Straight vertices do not."""
    vals: list[float] = []
    for i in range(len(pts)):
        info = minrad_branches_at(pts, i)
        if info.get("degenerate") or info.get("near_cusp"):
            return 0.0
        if info.get("near_straight"):
            continue
        radius = float(info["MinRad"])
        if math.isfinite(radius):
            vals.append(radius)
    return float(min(vals)) if vals else None


def pi_count_for(pts: np.ndarray) -> int:
    """octrope: floor(pi / max turning angle), at least 2."""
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
    count = int(math.floor(math.pi / max_turn))
    return max(2, count)


def _segment_distance_batch(
    p0: np.ndarray, p1: np.ndarray, q0: np.ndarray, q1: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Lumelsky segment distance. Parallel pairs use overlap, not T=0."""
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

    if np.any(parallel):
        # Perpendicular distance when projections overlap; otherwise endpoints.
        t_c = s1 / np.maximum(d1d1, 1e-30)
        t_d = np.sum(d1 * (q1 - p0), axis=1) / np.maximum(d1d1, 1e-30)
        lo_p = np.minimum(t_c, t_d)
        hi_p = np.maximum(t_c, t_d)
        overlap_lo = np.maximum(0.0, lo_p)
        overlap_hi = np.minimum(1.0, hi_p)
        overlap = overlap_hi > overlap_lo + 1e-15
        cross = np.cross(d1, d12)
        line_dist = np.linalg.norm(cross, axis=1) / np.sqrt(np.maximum(d1d1, 1e-30))
        s_ov = 0.5 * (overlap_lo + overlap_hi)
        # t along q: project the overlap point back. Use the fraction between C and D.
        span = t_d - t_c
        t_ov = np.where(np.abs(span) < 1e-15, 0.0, (s_ov - t_c) / span)
        t_ov = np.clip(t_ov, 0.0, 1.0)
        # Endpoint fallback distances for non-overlapping parallel pairs.
        def _pt_seg(point, a, b):
            ab = b - a
            ab2 = np.sum(ab * ab, axis=1)
            u = np.sum((point - a) * ab, axis=1) / np.maximum(ab2, 1e-30)
            u = np.clip(u, 0.0, 1.0)
            closest = a + u[:, None] * ab
            return np.linalg.norm(point - closest, axis=1), u

        d_p0, _ = _pt_seg(p0, q0, q1)
        d_p1, _ = _pt_seg(p1, q0, q1)
        d_q0, u_q0 = _pt_seg(q0, p0, p1)
        d_q1, u_q1 = _pt_seg(q1, p0, p1)
        endpoint_stack = np.vstack([d_p0, d_p1, d_q0, d_q1])
        which = np.argmin(endpoint_stack, axis=0)
        endpoint_dist = endpoint_stack[which, np.arange(len(which))]
        use_overlap = parallel & overlap
        use_end = parallel & ~overlap
        dist = np.where(use_overlap, line_dist, np.where(use_end, endpoint_dist, dist))
        s = np.where(use_overlap, s_ov, s)
        t = np.where(use_overlap, t_ov, t)
        # Represent endpoint minima by the corresponding parameter.
        s = np.where(use_end & (which == 0), 0.0, s)
        s = np.where(use_end & (which == 1), 1.0, s)
        s = np.where(use_end & (which == 2), u_q0, s)
        s = np.where(use_end & (which == 3), u_q1, s)
        t = np.where(use_end & (which == 0), np.clip(t_c, 0.0, 1.0), t)
        t = np.where(use_end & (which == 1), np.clip(t_d, 0.0, 1.0), t)
        t = np.where(use_end & (which == 2), 0.0, t)
        t = np.where(use_end & (which == 3), 1.0, t)
    return s, t, dist


def _wedge_ok(v0: np.ndarray, v1: np.ndarray, v2: np.ndarray, far: np.ndarray) -> np.ndarray:
    """octrope wedge_check: chord must lie in the exterior wedge at v1."""
    slab = v2 - v1
    ramp = v0 - v1
    far_end = far - v1
    slab_n = np.linalg.norm(slab, axis=1)
    ramp_n = np.linalg.norm(ramp, axis=1)
    d_slab = np.sum(slab * far_end, axis=1) / np.maximum(slab_n, 1e-30)
    d_ramp = np.sum(ramp * far_end, axis=1) / np.maximum(ramp_n, 1e-30)
    return (d_slab <= 0.0) & (d_ramp <= 0.0)


def critical_self_distance(pts: np.ndarray) -> dict[str, Any]:
    """Minimum doubly-critical self-distance with octrope local exclusion."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    count = pi_count_for(p)
    ii, jj = np.triu_indices(n, k=1)
    sep = jj - ii
    mask = (sep >= count) & (sep <= n - count)
    ii = ii[mask]
    jj = jj[mask]
    if len(ii) == 0:
        return {
            "search_complete": False,
            "pi_count": count,
            "n_pairs_tested": 0,
            "min_critical_distance": None,
            "reason": "no non-excluded edge pairs",
        }
    p0 = p[ii]
    p1 = p[(ii + 1) % n]
    q0 = p[jj]
    q1 = p[(jj + 1) % n]
    s, t, dist = _segment_distance_batch(p0, p1, q0, q1)
    tol = 1e-9
    s_end = s >= 1.0 - tol
    t_end = t >= 1.0 - tol
    s_start = s <= tol
    t_start = t <= tol
    far_j = (1.0 - t)[:, None] * q0 + t[:, None] * q1
    far_i = (1.0 - s)[:, None] * p0 + s[:, None] * p1
    w_i = _wedge_ok(p[(ii - 1) % n], p0, p1, far_j)
    w_j = _wedge_ok(p[(jj - 1) % n], q0, q1, far_i)
    # Closed curves attribute s=1 / t=1 to the next edge.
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
            "reason": "search finished and found no critical pair",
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
        "raw_min_distance_among_tested": float(np.min(dist)),
    }


def active_contacts(
    pts: np.ndarray,
    *,
    cutoff: float,
    max_contacts: int = 2000,
) -> dict[str, Any]:
    """Critical pairs with length <= cutoff. Truncation is marked incomplete."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    count = pi_count_for(p)
    ii, jj = np.triu_indices(n, k=1)
    sep = jj - ii
    mask = (sep >= count) & (sep <= n - count)
    ii = ii[mask]
    jj = jj[mask]
    if len(ii) == 0:
        return {"struts": [], "truncated": False, "n_within_cutoff": 0, "search_complete": False}
    s, t, dist = _segment_distance_batch(
        p[ii], p[(ii + 1) % n], p[jj], p[(jj + 1) % n]
    )
    tol = 1e-9
    s_end = s >= 1.0 - tol
    t_end = t >= 1.0 - tol
    s_start = s <= tol
    t_start = t <= tol
    far_j = (1.0 - t)[:, None] * p[jj] + t[:, None] * p[(jj + 1) % n]
    far_i = (1.0 - s)[:, None] * p[ii] + s[:, None] * p[(ii + 1) % n]
    w_i = _wedge_ok(p[(ii - 1) % n], p[ii], p[(ii + 1) % n], far_j)
    w_j = _wedge_ok(p[(jj - 1) % n], p[jj], p[(jj + 1) % n], far_i)
    accept = (~s_end) & (~t_end) & (dist <= cutoff)
    accept &= np.where(s_start, w_i, True)
    accept &= np.where(t_start, w_j, True)
    idx = np.flatnonzero(accept)
    truncated = bool(len(idx) > max_contacts)
    if truncated:
        order = np.argsort(dist[idx])[:max_contacts]
        idx = idx[order]
    struts = []
    for k in idx:
        struts.append(
            {
                "component_a": 0,
                "component_b": 0,
                "lead_vert_a": int(ii[k]),
                "lead_vert_b": int(jj[k]),
                "s": float(s[k]),
                "t": float(t[k]),
                "length": float(dist[k]),
                "compression": 0.0,
                "multiplier_native": 0.0,
            }
        )
    return {
        "struts": struts,
        "kinks": [],
        "n_struts": len(struts),
        "n_kinks": 0,
        "truncated": truncated,
        "n_within_cutoff": int(accept.sum()),
        "search_complete": not truncated,
        "cutoff": float(cutoff),
        "origin": "independent_fractional_search",
    }


def method_b_thickness(pts: np.ndarray, *, lambda_stiffness: float = LAMBDA_STIFFNESS) -> dict[str, Any]:
    radius = min_minrad(pts)
    search = critical_self_distance(pts)
    dcsd = search.get("min_critical_distance")
    half = None if dcsd is None else 0.5 * float(dcsd)
    minrad_term = None
    if radius is not None and lambda_stiffness > 0:
        minrad_term = float(radius) / float(lambda_stiffness)
    if not search.get("search_complete") or half is None:
        return {
            "Thi_full": None,
            "min_MinRad": radius,
            "minrad_over_lambda": minrad_term,
            "min_global_self_distance": dcsd,
            "min_global_self_distance_over_2": half,
            "limiting": "UNRESOLVED",
            "completeness_status": "UNRESOLVED",
            "self_distance_searched": bool(search.get("search_complete")),
            "search": search,
            "definition": "Thi_full=min(MinRad/lambda, DCSD/2). MinRad alone is not thickness.",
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
        "Thi_full": thi,
        "min_MinRad": radius,
        "minrad_over_lambda": minrad_term,
        "min_global_self_distance": float(dcsd),
        "min_global_self_distance_over_2": half,
        "limiting": limiting,
        "completeness_status": "INDEPENDENT_COMPLETE",
        "self_distance_searched": True,
        "search": search,
        "lambda": float(lambda_stiffness),
        "definition": "Thi_full=min(MinRad/lambda, DCSD/2) with local exclusion and wedge criticality.",
    }


def promote_minrad_only(minrad: float | None) -> dict[str, Any]:
    """Explicit refusal: a MinRad number is not a full thickness."""
    return {
        "Thi_full": None,
        "min_MinRad": minrad,
        "min_global_self_distance_over_2": None,
        "limiting": "MinRad_only",
        "completeness_status": "UNRESOLVED",
        "reason": "MinRad is not full thickness",
    }


def _run_native(pts: np.ndarray, *, lambda_stiffness: float) -> dict[str, Any] | None:
    if not NATIVE_EXE.is_file():
        return None
    tmp = NATIVE_EXE.parent / "_tmp_thickness.xyz"
    write_xyz(tmp, pts)
    try:
        proc = subprocess.run(
            [str(NATIVE_EXE), str(tmp), f"{lambda_stiffness:.17g}"],
            capture_output=True,
            text=True,
            check=False,
        )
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
    payload["source"] = str(NATIVE_EXE)
    return payload


def logfile_thickness(path: Path | None) -> float | None:
    if path is None:
        return None
    return last_logfile_value(Path(path))


def measure_full_thickness(
    pts: np.ndarray,
    *,
    lambda_stiffness: float = LAMBDA_STIFFNESS,
    native_logfile: Path | None = None,
) -> dict[str, Any]:
    """Combine Method A (octrope or a thickness logfile) with Method B."""
    independent = method_b_thickness(pts, lambda_stiffness=lambda_stiffness)
    native = _run_native(pts, lambda_stiffness=lambda_stiffness)
    logged = logfile_thickness(native_logfile)
    method_a = None
    method_a_origin = None
    if native and native.get("available") and native.get("thickness") is not None:
        method_a = float(native["thickness"])
        method_a_origin = "octrope_cli"
    elif logged is not None:
        method_a = float(logged)
        method_a_origin = "ridgerunner_thickness_logfile"
    method_b = independent.get("Thi_full")
    if method_b is None and method_a is None:
        thi = None
        status = "UNRESOLVED"
    elif method_a is None:
        thi = float(method_b)
        status = str(independent["completeness_status"])
    elif method_b is None:
        thi = float(method_a)
        status = "NATIVE_ONLY"
    else:
        diff = abs(float(method_a) - float(method_b))
        if diff <= TOL_NATIVE_INDEP_AGREE_ABS:
            thi = float(method_a)
            status = "NATIVE_AND_INDEPENDENT_AGREE"
        else:
            thi = float(min(method_a, method_b))
            status = "METHODS_DISAGREE"
    limiting = independent.get("limiting")
    if method_a is not None and native and native.get("available"):
        poca_half = 0.5 * float(native["poca"]) if native.get("poca") is not None else None
        mr = float(native["minrad"]) / lambda_stiffness if native.get("minrad") is not None else None
        if poca_half is not None and mr is not None:
            if abs(poca_half - mr) <= 1e-8:
                limiting = "both"
            elif thi is not None and abs(thi - mr) <= abs(thi - poca_half):
                limiting = "MinRad"
            else:
                limiting = "self_distance"
    return {
        "Thi_full": thi,
        "min_MinRad": independent.get("min_MinRad"),
        "minrad_over_lambda": independent.get("minrad_over_lambda"),
        "min_global_self_distance": independent.get("min_global_self_distance"),
        "min_global_self_distance_over_2": independent.get("min_global_self_distance_over_2"),
        "limiting": limiting,
        "completeness_status": status,
        "method_A_Thi": method_a,
        "method_A_origin": method_a_origin,
        "method_B_Thi": method_b,
        "native": native,
        "logfile_Thi": logged,
        "independent": {k: v for k, v in independent.items() if k != "search"},
        "closest_pair": independent.get("search"),
        "lambda": float(lambda_stiffness),
        "minrad_is_not_full_thickness": True,
    }


def compile_native_tool() -> dict[str, Any]:
    """Build Method A if gcc and libplCurve are present. Failure leaves Method B in force."""
    import os

    gcc = Path(r"C:\msys64\mingw64\bin\gcc.exe")
    src = NATIVE_EXE.parent / "octrope_thickness.c"
    include = Path(r"C:\workspace\projects\ridge_plcurve\src")
    lib_plc = Path(r"C:\workspace\projects\ridge_plcurve\build-mingw\libplCurve.a")
    lib_judy = Path(r"C:\workspace\projects\ridge_plcurve\build-mingw\libJudy.a")
    if NATIVE_EXE.is_file():
        return {"built": True, "exe": str(NATIVE_EXE), "cached": True}
    missing = [str(p) for p in (gcc, src, include, lib_plc, lib_judy) if not p.exists()]
    if missing:
        return {"built": False, "reason": "missing build inputs", "missing": missing}
    env = os.environ.copy()
    env["PATH"] = str(gcc.parent) + os.pathsep + env.get("PATH", "")
    cmd = [
        str(gcc),
        "-O2",
        "-fopenmp",
        f"-I{include}",
        str(src),
        str(lib_plc),
        str(lib_judy),
        "-lgsl",
        "-lgslcblas",
        "-lm",
        "-o",
        str(NATIVE_EXE),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return {
        "built": proc.returncode == 0 and NATIVE_EXE.is_file(),
        "returncode": proc.returncode,
        "stderr": (proc.stderr or "")[-1500:],
        "exe": str(NATIVE_EXE),
        "command": cmd,
    }


def brute_critical_distance(pts: np.ndarray) -> float | None:
    """Scalar reference used to validate the vectorised search on small polygons."""
    report = critical_self_distance(pts)
    # Recompute with an explicit Python pair loop calling the same batch of size 1.
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    count = pi_count_for(p)
    best = None
    for i in range(n):
        for j in range(i + 1, n):
            sep = j - i
            if sep < count or sep > n - count:
                continue
            s, t, dist = _segment_distance_batch(
                p[i : i + 1],
                p[(i + 1) % n : (i + 1) % n + 1] if (i + 1) < n else p[0:1],
                p[j : j + 1],
                p[(j + 1) % n : (j + 1) % n + 1] if (j + 1) < n else p[0:1],
            )
            # The slice trick fails when i+1 wraps inside a slice of the original.
            s, t, dist = _segment_distance_batch(
                p[np.array([i])],
                p[np.array([(i + 1) % n])],
                p[np.array([j])],
                p[np.array([(j + 1) % n])],
            )
            tol = 1e-9
            if float(s[0]) >= 1.0 - tol or float(t[0]) >= 1.0 - tol:
                continue
            far_j = (1.0 - float(t[0])) * p[j] + float(t[0]) * p[(j + 1) % n]
            far_i = (1.0 - float(s[0])) * p[i] + float(s[0]) * p[(i + 1) % n]
            if float(s[0]) <= tol:
                ok = _wedge_ok(p[np.array([(i - 1) % n])], p[np.array([i])], p[np.array([(i + 1) % n])], far_j[None, :])
                if not bool(ok[0]):
                    continue
            if float(t[0]) <= tol:
                ok = _wedge_ok(p[np.array([(j - 1) % n])], p[np.array([j])], p[np.array([(j + 1) % n])], far_i[None, :])
                if not bool(ok[0]):
                    continue
            value = float(dist[0])
            if best is None or value < best:
                best = value
    if report.get("min_critical_distance") is None and best is None:
        return None
    if report.get("min_critical_distance") is None or best is None:
        raise AssertionError("vectorised and brute searches disagreed on existence")
    if abs(float(report["min_critical_distance"]) - best) > 1e-8:
        raise AssertionError(
            f"vectorised {report['min_critical_distance']} != brute {best}"
        )
    return best
