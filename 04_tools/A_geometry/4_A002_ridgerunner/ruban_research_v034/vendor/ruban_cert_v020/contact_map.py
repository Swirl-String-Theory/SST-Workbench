"""Contact skeleton parsing and arc-length-normalized contact-map comparison."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np

from .geometry import total_length


def parse_struts_file(path: Path | str) -> dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        return {
            "struts": [],
            "kinks": [],
            "n_struts": 0,
            "n_kinks": 0,
            "raw_header": None,
            "source": None,
        }
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    struts: list[dict[str, Any]] = []
    kinks: list[dict[str, Any]] = []
    mode = None
    header = None
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        upper = line.upper()
        if upper.startswith("STRUTS"):
            mode = "struts"
            continue
        if upper.startswith("MINRAD") or upper.startswith("MRSTRUT") or upper.startswith("KINKS"):
            mode = "kinks"
            continue
        parts = line.split()
        if mode == "struts" and header is None and len(parts) >= 2:
            try:
                header = (int(float(parts[0])), int(float(parts[1])))
                continue
            except ValueError:
                pass
        if mode == "struts" and len(parts) >= 4:
            try:
                entry: dict[str, Any] = {
                    "component_a": int(float(parts[0])),
                    "vertex_a": int(float(parts[1])),
                    "component_b": int(float(parts[2])),
                    "vertex_b": int(float(parts[3])),
                }
                if len(parts) >= 5:
                    entry["length"] = float(parts[4])
                if len(parts) >= 6:
                    entry["multiplier_lambda"] = float(parts[5])
                struts.append(entry)
            except ValueError:
                continue
        elif mode == "kinks" and len(parts) >= 2:
            try:
                entry = {
                    "component": int(float(parts[0])),
                    "vertex": int(float(parts[1])),
                }
                if len(parts) >= 3:
                    entry["multiplier_mu"] = float(parts[2])
                kinks.append(entry)
            except ValueError:
                continue
    return {
        "struts": struts,
        "kinks": kinks,
        "n_struts": len(struts),
        "n_kinks": len(kinks),
        "raw_header": header,
        "source": str(path),
    }


def cumulative_arc_params(pts: np.ndarray) -> np.ndarray:
    n = len(pts)
    e = np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)
    cum = np.zeros(n, dtype=np.float64)
    cum[1:] = np.cumsum(e[:-1])
    L = float(e.sum())
    if L <= 0:
        return cum
    return cum / L


def normalize_strut_pair(u: float, v: float) -> tuple[float, float]:
    u = u % 1.0
    v = v % 1.0
    if v < u:
        u, v = v, u
    return u, v


def contact_map_from_struts(pts: np.ndarray, strut_data: dict[str, Any]) -> dict[str, Any]:
    u_of = cumulative_arc_params(pts)
    pairs = []
    for s in strut_data.get("struts") or []:
        ia = int(s["vertex_a"]) % len(pts)
        ib = int(s["vertex_b"]) % len(pts)
        u, v = normalize_strut_pair(float(u_of[ia]), float(u_of[ib]))
        pairs.append(
            {
                "u": u,
                "v": v,
                "vertex_a": ia,
                "vertex_b": ib,
                "multiplier_lambda": s.get("multiplier_lambda"),
            }
        )
    kinks = []
    for k in strut_data.get("kinks") or []:
        iv = int(k["vertex"]) % len(pts)
        kinks.append(
            {
                "u": float(u_of[iv]),
                "vertex": iv,
                "multiplier_mu": k.get("multiplier_mu"),
            }
        )
    return {
        "n_struts": len(pairs),
        "n_kinks": len(kinks),
        "strut_pairs_u": pairs,
        "kinks_u": kinks,
        "length": total_length(pts),
        "comparison_norm": "cyclic_min_L1_after_origin_shift_and_endpoint_swap",
    }


def contact_map_distance(a: dict[str, Any], b: dict[str, Any], n_shifts: int = 64) -> dict[str, Any]:
    """Compare contact supports after cyclic shifts / endpoint exchange."""
    pa = [(p["u"], p["v"]) for p in a.get("strut_pairs_u") or []]
    pb = [(p["u"], p["v"]) for p in b.get("strut_pairs_u") or []]
    if not pa and not pb:
        return {"distance": 0.0, "status": "both_empty", "n_a": 0, "n_b": 0}
    if not pa or not pb:
        return {
            "distance": 1.0,
            "status": "one_empty",
            "n_a": len(pa),
            "n_b": len(pb),
        }

    def shifted(pairs: list[tuple[float, float]], s: float) -> list[tuple[float, float]]:
        out = []
        for u, v in pairs:
            out.append(normalize_strut_pair((u + s) % 1.0, (v + s) % 1.0))
        return out

    def set_dist(x: list[tuple[float, float]], y: list[tuple[float, float]]) -> float:
        # Hausdorff-like mean nearest-neighbor L1 on torus after sorting
        if not x or not y:
            return 1.0

        def d_pair(p, q):
            return abs(p[0] - q[0]) + abs(p[1] - q[1])

        dxy = [min(d_pair(p, q) for q in y) for p in x]
        dyx = [min(d_pair(q, p) for p in x) for q in y]
        return 0.5 * (float(sum(dxy) / len(dxy)) + float(sum(dyx) / len(dyx)))

    best = float("inf")
    for i in range(n_shifts):
        s = i / n_shifts
        best = min(best, set_dist(shifted(pa, s), pb))
    return {
        "distance": best,
        "status": "compared",
        "n_a": len(pa),
        "n_b": len(pb),
        "norm": "mean_nearest_L1_after_cyclic_shift",
    }
