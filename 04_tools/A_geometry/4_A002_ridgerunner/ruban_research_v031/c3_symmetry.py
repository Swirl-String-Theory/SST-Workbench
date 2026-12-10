"""Exploratory C3 residual. Not imposed during optimisation."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .constants import C3_EXPLORATORY_MAX


def _rotation_about(axis: np.ndarray, angle: float) -> np.ndarray:
    u = np.asarray(axis, dtype=np.float64)
    nrm = float(np.linalg.norm(u))
    if nrm < 1e-15:
        return np.eye(3)
    u = u / nrm
    k = np.array(
        [[0.0, -u[2], u[1]], [u[2], 0.0, -u[0]], [-u[1], u[0], 0.0]],
        dtype=np.float64,
    )
    return np.eye(3) + math.sin(angle) * k + (1.0 - math.cos(angle)) * (k @ k)


def _residual(points: np.ndarray, rolled: np.ndarray, rotation: np.ndarray) -> float:
    mapped = points @ rotation.T
    num = float(np.sum((mapped - rolled) ** 2))
    den = float(np.sum(points**2))
    if den <= 1e-30:
        return float("inf")
    return math.sqrt(num / den)


def c3_residual(pts: np.ndarray, *, n_starts: int = 12) -> dict[str, Any]:
    """Minimise the index-shift residual over ±120 degree rotations.

    Requires N divisible by 3. The search is exploratory and is not a
    constraint of the ropelength problem.
    """
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    if n % 3 != 0:
        return {
            "execution_state": "NOT_EXECUTED",
            "scientific_status": "BLOCKED",
            "reason": f"N={n} is not divisible by 3; index-N/3 residual is undefined",
            "epsilon_C3": None,
            "threshold": C3_EXPLORATORY_MAX,
            "threshold_source": "v0.3.1 exploratory freeze; not SST Canon",
        }
    xc = p.mean(axis=0)
    centered = p - xc
    shift = n // 3
    rolled = np.roll(centered, -shift, axis=0)
    angles = (2.0 * math.pi / 3.0, -2.0 * math.pi / 3.0)
    starts = [np.array([0.0, 0.0, 1.0]), np.array([0.0, 0.0, -1.0])]
    rng = np.random.default_rng(154)
    for _ in range(n_starts):
        v = rng.normal(size=3)
        starts.append(v)
    best = None
    for angle in angles:
        for raw in starts:
            axis = raw / max(float(np.linalg.norm(raw)), 1e-15)
            # Local refinement on the sphere by coordinate descent in angle space.
            theta = math.acos(float(np.clip(axis[2], -1.0, 1.0)))
            phi = math.atan2(axis[1], axis[0])

            def loss(th: float, ph: float, ang: float = angle) -> float:
                ax = np.array(
                    [
                        math.sin(th) * math.cos(ph),
                        math.sin(th) * math.sin(ph),
                        math.cos(th),
                    ]
                )
                return _residual(centered, rolled, _rotation_about(ax, ang))

            step = 0.4
            cur = loss(theta, phi)
            for _ in range(24):
                improved = False
                for dth, dph in ((step, 0.0), (-step, 0.0), (0.0, step), (0.0, -step)):
                    trial = loss(theta + dth, phi + dph)
                    if trial < cur:
                        theta += dth
                        phi += dph
                        cur = trial
                        improved = True
                        break
                if not improved:
                    step *= 0.5
                    if step < 1e-4:
                        break
            axis = np.array(
                [
                    math.sin(theta) * math.cos(phi),
                    math.sin(theta) * math.sin(phi),
                    math.cos(theta),
                ]
            )
            row = {
                "epsilon": cur,
                "angle_rad": angle,
                "angle_deg": float(math.degrees(angle)),
                "axis": axis.tolist(),
            }
            if best is None or row["epsilon"] < best["epsilon"]:
                best = row
    assert best is not None
    edges = np.linalg.norm(np.roll(p, -1, axis=0) - p, axis=1)
    edge_shift = float(np.linalg.norm(edges - np.roll(edges, -shift)) / max(float(np.linalg.norm(edges)), 1e-30))
    return {
        "execution_state": "EXECUTED",
        "N": n,
        "shift": shift,
        "epsilon_C3": best["epsilon"],
        "angle_deg": best["angle_deg"],
        "axis": best["axis"],
        "edge_length_periodicity_residual": edge_shift,
        "threshold": C3_EXPLORATORY_MAX,
        "threshold_source": "v0.3.1 exploratory freeze C3_EXPLORATORY_MAX=1e-2; not SST Canon",
        "below_exploratory_threshold": bool(best["epsilon"] <= C3_EXPLORATORY_MAX),
        "index_shift_defined": True,
        "note": (
            "Index periodicity and this spatial residual are different. "
            "A small index-kink spacing is not spatial C3 symmetry."
        ),
    }
