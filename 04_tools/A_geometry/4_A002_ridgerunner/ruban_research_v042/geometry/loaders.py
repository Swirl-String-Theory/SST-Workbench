"""Load immutable polygonal candidates with identity hashes."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np

from ruban_research_v042.constants import (
    HIST_N,
    HIST_P,
    HIST_Q,
    HIST_R0,
    HIST_R_AMP,
    HIST_THI_POLY_RUBAN,
    HIST_THI_POLY_T05,
    SEED_XYZ_SHA256,
    T05_VECT_SHA256,
)
from ruban_research_v042.hashutil import sha256_array, sha256_file
from ruban_research_v042.paths import IMMUTABLE_INPUTS, V020_CERT, V030


def ruban_curve(
    t: np.ndarray,
    *,
    R0: float = HIST_R0,
    r0: float = HIST_R_AMP,
    p: int = HIST_P,
    q: int = HIST_Q,
) -> np.ndarray:
    s = R0 + r0 * np.sin(q * t)
    return np.column_stack([s * np.cos(p * t), s * np.sin(p * t), r0 * np.cos(q * t)])


def sample_polygon(n: int = HIST_N, **kw: Any) -> np.ndarray:
    t = 2.0 * math.pi * np.arange(n, dtype=np.float64) / n
    return ruban_curve(t, **kw)


def polygon_length(pts: np.ndarray) -> float:
    return float(np.sum(np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)))


def load_xyz(path: Path) -> np.ndarray:
    pts = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.strip().split()
        if len(parts) >= 3:
            pts.append([float(parts[0]), float(parts[1]), float(parts[2])])
    if len(pts) < 4:
        raise ValueError(f"too few points in {path}")
    return np.asarray(pts, dtype=np.float64)


def load_vect(path: Path) -> np.ndarray:
    pts = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.strip().split()
        if len(parts) == 3:
            try:
                pts.append([float(parts[0]), float(parts[1]), float(parts[2])])
            except ValueError:
                continue
    if len(pts) < 4:
        raise ValueError(f"could not parse VECT vertices from {path}")
    return np.asarray(pts, dtype=np.float64)


def resolve_r512_analytic() -> dict[str, Any]:
    """Primary R512 = analytic Ruban N512 (same generation as historical chat-audit)."""
    pts = sample_polygon()
    return {
        "id": "R512",
        "role": "Primary analytical polygonal reference",
        "points": pts,
        "Ng": len(pts),
        "geometry_hash": sha256_array(pts),
        "source": "analytic_sample_polygon_N512_B0_0.154",
        "length": polygon_length(pts),
        "thickness_historical": HIST_THI_POLY_RUBAN,
    }


def resolve_r512_file() -> dict[str, Any]:
    path = IMMUTABLE_INPUTS / "analytic_ruban" / "centreline_raw_N512.xyz"
    if not path.is_file():
        alt = V020_CERT / "inputs" / "centreline_raw_N512.xyz"
        path = alt
    digest = sha256_file(path)
    pts = load_xyz(path)
    return {
        "id": "R512-FILE",
        "role": "Original Ruban R0154 N512 file",
        "points": pts,
        "Ng": len(pts),
        "geometry_hash": sha256_array(pts),
        "file_sha256": digest,
        "file_sha256_expected": SEED_XYZ_SHA256,
        "file_sha_match": digest.lower() == SEED_XYZ_SHA256.lower(),
        "path": str(path),
        "length": polygon_length(pts),
        "thickness_historical": HIST_THI_POLY_RUBAN,
    }


def resolve_t300() -> dict[str, Any]:
    path = IMMUTABLE_INPUTS / "T05" / "geom_t05.final.vect"
    if not path.is_file():
        cands = list((V030 / "experiments" / "T05" / "full").rglob("*.final.vect"))
        if not cands:
            raise FileNotFoundError("T05 final.vect not found")
        path = cands[-1]
    digest = sha256_file(path)
    pts = load_vect(path)
    return {
        "id": "T300",
        "role": "Original T05 full N300",
        "points": pts,
        "Ng": len(pts),
        "geometry_hash": sha256_array(pts),
        "file_sha256": digest,
        "file_sha256_expected": T05_VECT_SHA256,
        "file_sha_match": digest.lower() == T05_VECT_SHA256.lower(),
        "path": str(path),
        "length": polygon_length(pts),
        "thickness_historical": HIST_THI_POLY_T05,
    }


def circular_ring(n: int = 256, radius: float = 1.0) -> dict[str, Any]:
    t = 2.0 * math.pi * np.arange(n, dtype=np.float64) / n
    pts = np.column_stack([radius * np.cos(t), radius * np.sin(t), np.zeros(n)])
    return {
        "id": "RING",
        "role": "Circular vortex ring positive RE control",
        "points": pts,
        "Ng": n,
        "geometry_hash": sha256_array(pts),
        "length": polygon_length(pts),
    }
