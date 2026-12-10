"""Independent continuous analytical Ruban residual audit (separate from polygonal IUT).

Reproduces selected S1/S3 ε references. Does not hardcode measured values as results.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ruban_research_v042.constants import (
    CONTINUOUS_AUDIT_NE,
    CONTINUOUS_AUDIT_NQ,
    CONTINUOUS_AUDIT_REF,
    GAMMA_NORM,
    L_I_MATCHED,
    S3_FIXED_DELTA,
)
from ruban_research_v042.geometry.ruban_analytics import R0_for_matched_impulse, ruban_point, ruban_tangent
from ruban_research_v042.independent_audit.biot_savart_reference import analytic_segment_velocity
from ruban_research_v042.independent_audit.projected_fit_reference import projected_normal_residual


def _continuous_polyline(B0: float, R0: float, n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sample continuous curve as polyline for segment Rosenhead; return pts, tangents@nodes, ds."""
    t = 2.0 * math.pi * np.arange(n) / n
    pts = np.array([ruban_point(float(ti), R0, B0) for ti in t])
    tans = np.array([ruban_tangent(float(ti), R0, B0) for ti in t])
    # arclength weights via |r'(t)| * dt
    speeds = np.linalg.norm(tans, axis=1)
    ds = speeds * (2.0 * math.pi / n)
    return pts, tans, ds


def _bs_on_samples(pts: np.ndarray, samples: np.ndarray, delta: float) -> np.ndarray:
    """Pure Rosenhead polygonal BS on the sampled continuous curve (audit lane)."""
    n = len(pts)
    acc = np.zeros_like(samples)
    for j in range(n):
        origin = pts[j]
        edge = pts[(j + 1) % n] - pts[j]
        acc += analytic_segment_velocity(origin, edge, samples, delta)
    return (GAMMA_NORM / (4.0 * math.pi)) * acc


def evaluate_continuous(
    B0: float,
    *,
    protocol: str,
    nq: int = CONTINUOUS_AUDIT_NQ,
    ne: int = CONTINUOUS_AUDIT_NE,
) -> dict[str, Any]:
    """protocol: S1 (delta/L=0.05, fixed R0=1 length-normalised) or S3 (matched I, fixed delta)."""
    # Use Ne-edge discretisation of the continuous curve; Nq evaluation samples along arcs
    if protocol == "S1":
        R0 = 1.0
        pts, tans, ds = _continuous_polyline(B0, R0, ne)
        L = float(np.sum(ds))
        # rescale to historical continuous length scale roughly via R0=1 family
        delta = 0.05 * L
    elif protocol == "S3":
        R0 = R0_for_matched_impulse(B0, L_I_MATCHED)
        pts, tans, ds = _continuous_polyline(B0, R0, ne)
        delta = S3_FIXED_DELTA
        L = float(np.sum(ds))
    else:
        raise ValueError(protocol)

    # Evaluation samples: subsample/upsample edges to ~Nq points
    m = max(1, nq // ne)
    samples = []
    weights = []
    tangents = []
    for j in range(ne):
        edge = pts[(j + 1) % ne] - pts[j]
        ell = float(np.linalg.norm(edge))
        # interpolate tangent
        t0 = tans[j]
        t1 = tans[(j + 1) % ne]
        for k in range(m):
            tau = (k + 0.5) / m
            samples.append(pts[j] + tau * edge)
            weights.append(ell / m)
            tangents.append((1 - tau) * t0 + tau * t1)
    samples = np.asarray(samples)
    weights = np.asarray(weights)
    tangents = np.asarray(tangents)
    # normalise tangents
    tn = np.linalg.norm(tangents, axis=1, keepdims=True)
    tangents = tangents / np.maximum(tn, 1e-30)
    vel = _bs_on_samples(pts, samples, delta)
    fit = projected_normal_residual(samples, vel, tangents, weights)
    return {
        "B0": B0,
        "protocol": protocol,
        "R0": R0,
        "delta": delta,
        "L": L,
        "Ne": ne,
        "Nq": len(samples),
        "epsilon": fit["relative_normal_residual"],
        "abs_rms": fit["absolute_normal_rms"],
        "U": fit["U"],
        "Omega": fit["Omega"],
        "representation": "continuous_sampled_polyline_audit",
        "note": "Separate from production polygonal IUT",
    }


def run_selected_points(B0_list: list[float]) -> dict[str, Any]:
    rows = []
    for b0 in B0_list:
        ref = CONTINUOUS_AUDIT_REF.get(float(b0)) or CONTINUOUS_AUDIT_REF.get(b0)
        # key may be float
        if ref is None:
            for k, v in CONTINUOUS_AUDIT_REF.items():
                if abs(float(k) - float(b0)) < 1e-12:
                    ref = v
                    break
        # Budget: use reduced Ne/Nq for smoke, full for few points
        ne = min(CONTINUOUS_AUDIT_NE, 1024)
        nq = min(CONTINUOUS_AUDIT_NQ, 2048)
        s1 = evaluate_continuous(float(b0), protocol="S1", nq=nq, ne=ne)
        s3 = evaluate_continuous(float(b0), protocol="S3", nq=nq, ne=ne)
        row = {
            "B0": float(b0),
            "S1_measured": s1["epsilon"],
            "S3_measured": s3["epsilon"],
            "S1_reference": None if ref is None else ref["S1"],
            "S3_reference": None if ref is None else ref["S3"],
            "S1_abs_diff": None if ref is None else abs(s1["epsilon"] - ref["S1"]),
            "S3_abs_diff": None if ref is None else abs(s3["epsilon"] - ref["S3"]),
            "Ne_used": ne,
            "Nq_used": nq,
            "note": "References are external targets to reproduce; not hardcoded as measurements",
        }
        rows.append(row)
    return {"rows": rows, "full_resolution_targets": {"Nq": CONTINUOUS_AUDIT_NQ, "Ne": CONTINUOUS_AUDIT_NE}}
