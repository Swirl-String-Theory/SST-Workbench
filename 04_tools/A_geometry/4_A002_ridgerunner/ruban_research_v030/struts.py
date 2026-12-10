"""Correct octrope/Ridgerunner strut file parsing with fractional edge positions.

Octrope strut line format (after STRUTS header and counts):
  component_a component_b lead_vert_a lead_vert_b  s  t  length  compression

where s,t in [0,1] are fractional positions along edges starting at lead_vert.
compression holds the native multiplier after resolve_force.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np


def parse_struts_file_fractional(path: Path | str) -> dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        return {
            "struts": [],
            "kinks": [],
            "n_struts": 0,
            "n_kinks": 0,
            "raw_header": None,
            "source": None,
            "parse_ok": False,
            "format": "octrope_strutfile_v1_fractional",
        }
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    struts: list[dict[str, Any]] = []
    kinks: list[dict[str, Any]] = []
    header = None
    # Collect numeric rows after STRUTS keyword.
    rows: list[list[str]] = []
    seen_struts = False
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.upper().startswith("STRUTS"):
            seen_struts = True
            continue
        if not seen_struts:
            continue
        parts = line.split()
        if header is None and len(parts) >= 2:
            try:
                header = (int(float(parts[0])), int(float(parts[1])))
                continue
            except ValueError:
                pass
        rows.append(parts)

    n_struts = int(header[0]) if header else 0
    n_mr = int(header[1]) if header else 0
    for parts in rows[:n_struts]:
        if len(parts) < 8:
            continue
        try:
            # octrope_strutfile_write order:
            # component[0], component[1], lead_vert[0], lead_vert[1], s, t, length, compression
            ca, cb = int(float(parts[0])), int(float(parts[1]))
            va, vb = int(float(parts[2])), int(float(parts[3]))
            s = float(parts[4])
            t = float(parts[5])
            length = float(parts[6])
            compression = float(parts[7])
            struts.append(
                {
                    "component_a": ca,
                    "component_b": cb,
                    "lead_vert_a": va,
                    "lead_vert_b": vb,
                    "s": s,
                    "t": t,
                    "length": length,
                    "compression": compression,
                    "multiplier_native": compression,
                }
            )
        except ValueError:
            continue
    for parts in rows[n_struts : n_struts + n_mr]:
        if len(parts) < 4:
            continue
        try:
            kinks.append(
                {
                    "component": int(float(parts[0])),
                    "vertex": int(float(parts[1])),
                    "mr": float(parts[2]),
                    "compression": float(parts[3]),
                    "multiplier_native": float(parts[3]),
                }
            )
        except ValueError:
            continue

    return {
        "struts": struts,
        "kinks": kinks,
        "n_struts": len(struts),
        "n_kinks": len(kinks),
        "raw_header": header,
        "header_n_struts": None if header is None else int(header[0]),
        "header_n_mrloc": None if header is None else int(header[1]),
        "source": str(path),
        "parse_ok": True,
        "format": "octrope_strutfile_v1_fractional",
        "field_map": {
            "parts[0:4]": "component_a, component_b, lead_vert_a, lead_vert_b",
            "parts[4:8]": "s, t, length, compression(=native multiplier)",
        },
        "legacy_parser_bug_note": (
            "v0.2.x contact_map.parse_struts_file treated parts[4] as length and "
            "parts[5] as multiplier, ignoring fractional s,t and true compression."
        ),
    }


def point_on_edge(pts: np.ndarray, lead: int, frac: float) -> np.ndarray:
    """P(s) = (1-s) X_i + s X_{i+1} with periodic indexing."""
    n = len(pts)
    i = int(lead) % n
    j = (i + 1) % n
    s = float(frac)
    return (1.0 - s) * pts[i] + s * pts[j]


def strut_endpoints(pts: np.ndarray, strut: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    p = point_on_edge(pts, strut["lead_vert_a"], strut["s"])
    q = point_on_edge(pts, strut["lead_vert_b"], strut["t"])
    return p, q


def reconstruct_strut_distances(pts: np.ndarray, strut_data: dict[str, Any]) -> dict[str, Any]:
    errs = []
    rows = []
    for i, s in enumerate(strut_data.get("struts") or []):
        p, q = strut_endpoints(pts, s)
        dist = float(np.linalg.norm(p - q))
        reported = s.get("length")
        abs_err = None if reported is None else abs(dist - float(reported))
        if abs_err is not None:
            errs.append(abs_err)
        rows.append(
            {
                "index": i,
                "dist_reconstructed": dist,
                "length_reported": reported,
                "abs_err": abs_err,
                "s": s["s"],
                "t": s["t"],
                "lead_a": s["lead_vert_a"],
                "lead_b": s["lead_vert_b"],
            }
        )
    max_err = max(errs) if errs else None
    return {
        "n": len(rows),
        "max_abs_distance_error": max_err,
        "mean_abs_distance_error": float(np.mean(errs)) if errs else None,
        "rows_sample": rows[:20],
        "all_finite": all(np.isfinite(r["dist_reconstructed"]) for r in rows),
    }
