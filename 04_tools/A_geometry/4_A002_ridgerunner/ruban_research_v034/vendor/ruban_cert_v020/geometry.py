"""Seed generation, hashes, edge stats, XYZ/VECT helpers."""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Iterable

import numpy as np

from .constants import B0, N_SEED, R0, R0_MINOR, SEED_SHA256_FLOAT64_LE

Point = tuple[float, float, float]


def ruban_trefoil(
    n: int = N_SEED,
    r0: float = R0_MINOR,
    r_major: float = R0,
    p: int = 2,
    q: int = 3,
) -> np.ndarray:
    """Analytic T(p,q) centerline, E010/Ruban phase, no repeated endpoint."""
    if n < 32:
        raise ValueError("n too small")
    t = 2.0 * math.pi * np.arange(n, dtype=np.float64) / n
    radial = r_major + r0 * np.sin(q * t)
    return np.column_stack(
        (
            radial * np.cos(p * t),
            radial * np.sin(p * t),
            r0 * np.cos(q * t),
        )
    )


def load_xyz(path: Path | str) -> np.ndarray:
    pts: list[list[float]] = []
    for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.replace(",", " ").split()
        if len(fields) < 3:
            raise ValueError(f"bad XYZ line: {raw!r}")
        pts.append([float(fields[0]), float(fields[1]), float(fields[2])])
    arr = np.asarray(pts, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != 3:
        raise ValueError(f"invalid XYZ array shape {arr.shape}")
    return arr


def write_xyz(path: Path | str, pts: np.ndarray) -> None:
    lines = [f"{x:.17g} {y:.17g} {z:.17g}" for x, y, z in np.asarray(pts, dtype=np.float64)]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def sha256_float64_le(pts: np.ndarray) -> str:
    arr = np.asarray(pts, dtype="<f8", order="C")
    return hashlib.sha256(arr.tobytes()).hexdigest()


def sha256_file(path: Path | str) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def closed_edge_lengths(pts: np.ndarray) -> np.ndarray:
    nxt = np.roll(pts, -1, axis=0)
    return np.linalg.norm(nxt - pts, axis=1)


def total_length(pts: np.ndarray) -> float:
    return float(closed_edge_lengths(pts).sum())


def edge_stats(pts: np.ndarray) -> dict[str, float]:
    e = closed_edge_lengths(pts)
    mean = float(e.mean())
    std = float(e.std(ddof=0))
    mn = float(e.min())
    mx = float(e.max())
    return {
        "ell_min": mn,
        "ell_max": mx,
        "ell_mean": mean,
        "ell_ratio": mx / mn if mn > 0 else float("inf"),
        "ell_cv": std / mean if abs(mean) > 1e-30 else float("inf"),
        "length": float(e.sum()),
        "n": int(len(e)),
    }


def remove_duplicate_endpoint(pts: np.ndarray, tol: float = 1e-9) -> np.ndarray:
    if len(pts) >= 2 and float(np.linalg.norm(pts[0] - pts[-1])) <= tol:
        return pts[:-1].copy()
    return np.asarray(pts, dtype=np.float64).copy()


def has_duplicate_endpoint(pts: np.ndarray, tol: float = 1e-9) -> bool:
    return len(pts) >= 2 and float(np.linalg.norm(pts[0] - pts[-1])) <= tol


def min_nonadjacent_distance_legacy(pts: np.ndarray, exclude: int = 8) -> float:
    """LEGACY diagnostic only — NOT geometric thickness / DCSD."""
    n = len(pts)
    dmin = float("inf")
    for i in range(n):
        for j in range(i + exclude, n - exclude + 1):
            if min((j - i) % n, (i - j) % n) < exclude:
                continue
            d = float(np.linalg.norm(pts[i] - pts[j]))
            if d < dmin:
                dmin = d
    return dmin


def polygonal_minrad_estimate(pts: np.ndarray) -> float:
    """Rawdon-style local MinRad estimate (inscribed radius at vertices).

    This is a polygonal curvature-radius diagnostic, not a full Octrope Thi_p.
    """
    n = len(pts)
    best = float("inf")
    for i in range(n):
        a = pts[(i - 1) % n]
        b = pts[i]
        c = pts[(i + 1) % n]
        u = a - b
        v = c - b
        lu = float(np.linalg.norm(u))
        lv = float(np.linalg.norm(v))
        if lu < 1e-15 or lv < 1e-15:
            continue
        cosang = float(np.dot(u, v) / (lu * lv))
        cosang = max(-1.0, min(1.0, cosang))
        ang = math.acos(cosang)
        if ang < 1e-12 or abs(math.pi - ang) < 1e-12:
            continue
        # MinRad = 0.5 * min(lu,lv) / tan(phi/2) with phi = pi - ang (turning)
        turn = math.pi - ang
        if turn <= 1e-12:
            continue
        mr = 0.5 * min(lu, lv) / math.tan(0.5 * turn)
        if mr < best:
            best = mr
    return best


def rop_rad(length: float, a_geom: float) -> float:
    if a_geom <= 0:
        raise ValueError("a_geom must be > 0")
    return length / a_geom


def rop_d(length: float, d_geom: float) -> float:
    if d_geom <= 0:
        raise ValueError("d_geom must be > 0")
    return length / d_geom


def verify_seed_against_formula(pts: np.ndarray, r0: float = R0_MINOR) -> float:
    regen = ruban_trefoil(n=len(pts), r0=r0)
    return float(np.max(np.linalg.norm(pts - regen, axis=1)))


def seed_manifest(pts: np.ndarray, *, source_path: str, text_sha: str) -> dict:
    arr_sha = sha256_float64_le(pts)
    return {
        "R0": R0,
        "r0_supporting_torus": R0_MINOR,
        "B0": B0,
        "N": int(len(pts)),
        "component_count": 1,
        "duplicate_endpoint": has_duplicate_endpoint(pts),
        "source_path": source_path,
        "sha256_text_file": text_sha,
        "sha256_float64_le_array": arr_sha,
        "sha256_reference_float64_le": SEED_SHA256_FLOAT64_LE,
        "float64_hash_match_reference": arr_sha == SEED_SHA256_FLOAT64_LE,
        "max_abs_error_vs_analytic": verify_seed_against_formula(pts),
        "length": total_length(pts),
        "legacy_min_nonadjacent_distance": min_nonadjacent_distance_legacy(pts),
        "legacy_distance_note": (
            "Legacy Grok exclude-window distance; NOT Thi / DCSD. Retained as diagnostic only."
        ),
        "smooth_nonlocal_distance_candidate_2_r0": 2.0 * R0_MINOR,
        "smooth_thickness_upper_bound_candidate_r0": R0_MINOR,
        "coordinate_convention": "E010/Ruban phase, dimensionless R0=1",
        "xi_physical_core": None,
        "note": "r0 is supporting-torus minor radius, NOT physical core xi",
    }


def points_to_vect_text(pts: np.ndarray, source_name: str = "centreline") -> str:
    n = len(pts)
    lines = [
        "VECT",
        f"1 {n} 1",
        f"-{n}",
        "1",
    ]
    for x, y, z in pts:
        lines.append(f"{x:.17g} {y:.17g} {z:.17g}")
    lines.append("0.2 0.65 1 1")
    lines.append(f"# from {source_name}")
    return "\n".join(lines) + "\n"


def parse_vect_points(path: Path | str) -> np.ndarray:
    tokens: list[str] = []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            tokens.extend(line.split())
    if not tokens or tokens[0] != "VECT":
        raise ValueError(f"{path}: not a VECT file")
    n_poly = int(tokens[1])
    n_vert = int(tokens[2])
    cursor = 4
    counts = [abs(int(tokens[cursor + i])) for i in range(n_poly)]
    cursor += n_poly
    cursor += n_poly  # color counts
    verts = []
    for i in range(n_vert):
        x = float(tokens[cursor + 3 * i])
        y = float(tokens[cursor + 3 * i + 1])
        z = float(tokens[cursor + 3 * i + 2])
        verts.append((x, y, z))
    pts = np.asarray(verts[: counts[0]], dtype=np.float64)
    return remove_duplicate_endpoint(pts)


def xyz_vect_roundtrip_ok(pts: np.ndarray, tmp_dir: Path) -> dict:
    tmp_dir.mkdir(parents=True, exist_ok=True)
    xyz1 = tmp_dir / "rt.xyz"
    vect = tmp_dir / "rt.vect"
    xyz2 = tmp_dir / "rt_back.xyz"
    write_xyz(xyz1, pts)
    vect.write_text(points_to_vect_text(pts, "roundtrip"), encoding="utf-8")
    back = parse_vect_points(vect)
    write_xyz(xyz2, back)
    err = float(np.max(np.linalg.norm(pts - back, axis=1))) if len(pts) == len(back) else float("inf")
    return {
        "n_in": int(len(pts)),
        "n_out": int(len(back)),
        "max_abs_error": err,
        "pass": len(pts) == len(back) and err < 1e-12,
        "orientation_preserved": bool(
            len(pts) == len(back)
            and float(np.linalg.norm(pts[1] - back[1])) <= float(np.linalg.norm(pts[1] - back[-1])) + 1e-12
        ),
    }


def perturb_isotopic(
    pts: np.ndarray,
    *,
    scale: float,
    seed: int,
) -> np.ndarray:
    """Small centroid-preserving random perturbation (topology not proved here)."""
    rng = np.random.default_rng(seed)
    noise = scale * rng.uniform(-1.0, 1.0, size=pts.shape)
    out = pts + noise
    out -= out.mean(axis=0)
    out += pts.mean(axis=0)
    return out


def apply_rigid(pts: np.ndarray, R: np.ndarray, t: np.ndarray) -> np.ndarray:
    return (pts @ R.T) + t


def cycle_origin(pts: np.ndarray, shift: int) -> np.ndarray:
    return np.roll(pts, -int(shift), axis=0)
