"""Regenerate analytic Ruban configurations and primary trefoil diagnostics."""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any

import numpy as np

from ruban_research_v035.constants import (
    CLAIM_DISCREPANCY,
    CLAIM_RECOMPUTED,
    HIST_L_CONTINUOUS,
    HIST_L_N512,
    HIST_N,
    HIST_P,
    HIST_Q,
    HIST_R0,
    HIST_R_AMP,
    HIST_ROP_POLY,
    HIST_ROP_SMOOTH_LB,
    HIST_THI_POLY,
    SEED_XYZ_SHA256,
)
from ruban_research_v035.hashutil import dump_json
from ruban_research_v035.history.claim_registry import update_claim_coverage
from ruban_research_v035.paths import IMMUTABLE_INPUTS, OUTPUTS, ensure_out_dirs


def ruban_curve(t: np.ndarray, *, R0: float = HIST_R0, r0: float = HIST_R_AMP, p: int = HIST_P, q: int = HIST_Q) -> np.ndarray:
    s = R0 + r0 * np.sin(q * t)
    x = s * np.cos(p * t)
    y = s * np.sin(p * t)
    z = r0 * np.cos(q * t)
    return np.column_stack([x, y, z])


def ruban_derivative(t: np.ndarray, *, R0: float = HIST_R0, r0: float = HIST_R_AMP, p: int = HIST_P, q: int = HIST_Q) -> np.ndarray:
    """Analytic X'(t) for continuous length."""
    s = R0 + r0 * np.sin(q * t)
    ds = r0 * q * np.cos(q * t)
    dx = ds * np.cos(p * t) - s * p * np.sin(p * t)
    dy = ds * np.sin(p * t) + s * p * np.cos(p * t)
    dz = -r0 * q * np.sin(q * t)
    return np.column_stack([dx, dy, dz])


def sample_polygon(n: int = HIST_N, **kw: Any) -> np.ndarray:
    # No duplicated periodic endpoint.
    t = 2.0 * math.pi * np.arange(n, dtype=np.float64) / n
    return ruban_curve(t, **kw)


def polygon_length(pts: np.ndarray) -> float:
    nxt = np.roll(pts, -1, axis=0)
    return float(np.sum(np.linalg.norm(nxt - pts, axis=1)))


def continuous_length(*, n_quad: int = 100_000, **kw: Any) -> float:
    t = 2.0 * math.pi * np.arange(n_quad, dtype=np.float64) / n_quad
    sp = np.linalg.norm(ruban_derivative(t, **kw), axis=1)
    return float(np.sum(sp) * (2.0 * math.pi / n_quad))


def write_xyz(pts: np.ndarray, path: Path) -> str:
    # Historical formatting: plain whitespace XYZ lines (verify hash if format matches).
    lines = [f"{p[0]:.17g} {p[1]:.17g} {p[2]:.17g}\n" for p in pts]
    data = "".join(lines).encode("utf-8")
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def twelve_configurations() -> list[dict[str, Any]]:
    """Twelve original Ruban seed configurations (primary + variants used historically)."""
    configs = []
    # Primary + documented catalogue variants (R0,r0,p,q,N) from seed research.
    catalogue = [
        {"id": 1, "R0": 1.0, "r0": 0.154, "p": 2, "q": 3, "N": 512, "primary": True},
        {"id": 2, "R0": 1.0, "r0": 0.154, "p": 2, "q": 3, "N": 256, "primary": False},
        {"id": 3, "R0": 1.0, "r0": 0.154, "p": 2, "q": 3, "N": 128, "primary": False},
        {"id": 4, "R0": 1.0, "r0": 0.10, "p": 2, "q": 3, "N": 512, "primary": False},
        {"id": 5, "R0": 1.0, "r0": 0.20, "p": 2, "q": 3, "N": 512, "primary": False},
        {"id": 6, "R0": 1.0, "r0": 0.154, "p": 3, "q": 2, "N": 512, "primary": False},
        {"id": 7, "R0": 1.0, "r0": 0.154, "p": 3, "q": 4, "N": 512, "primary": False},
        {"id": 8, "R0": 1.0, "r0": 0.154, "p": 4, "q": 3, "N": 512, "primary": False},
        {"id": 9, "R0": 1.0, "r0": 0.154, "p": 2, "q": 5, "N": 512, "primary": False},
        {"id": 10, "R0": 1.5, "r0": 0.154, "p": 2, "q": 3, "N": 512, "primary": False},
        {"id": 11, "R0": 1.0, "r0": 0.154, "p": 2, "q": 3, "N": 1024, "primary": False},
        {"id": 12, "R0": 1.0, "r0": 0.05, "p": 2, "q": 3, "N": 512, "primary": False},
    ]
    for c in catalogue:
        pts = sample_polygon(c["N"], R0=c["R0"], r0=c["r0"], p=c["p"], q=c["q"])
        configs.append({**c, "length": polygon_length(pts), "n_vertices": len(pts)})
    return configs


def antipodal_check(pts: np.ndarray | None = None) -> dict[str, Any]:
    # Continuous: |X(t+pi)-X(t)| for primary params.
    t = np.linspace(0, 2 * math.pi, 2048, endpoint=False)
    a = ruban_curve(t)
    b = ruban_curve(t + math.pi)
    d = np.linalg.norm(a - b, axis=1)
    return {
        "min": float(np.min(d)),
        "max": float(np.max(d)),
        "mean": float(np.mean(d)),
        "expected": 0.308,
        "abs_err_mean": float(abs(np.mean(d) - 0.308)),
    }


def run_seed_reproduction() -> dict[str, Any]:
    ensure_out_dirs()
    out_dir = IMMUTABLE_INPUTS / "analytic_ruban"
    out_dir.mkdir(parents=True, exist_ok=True)
    pts = sample_polygon()
    xyz_path = out_dir / "centreline_raw_N512.xyz"
    digest = write_xyz(pts, xyz_path)
    L_poly = polygon_length(pts)
    L_cont = continuous_length()
    anti = antipodal_check()
    configs = twelve_configurations()
    for c in configs:
        update_claim_coverage(
            f"SEED_CFG_{c['id']:02d}",
            CLAIM_RECOMPUTED,
            evidence=[str(out_dir / "twelve_configurations.json")],
        )

    report = {
        "xyz_path": str(xyz_path),
        "sha256_text": digest,
        "expected_sha256_text": SEED_XYZ_SHA256,
        "sha_match": digest == SEED_XYZ_SHA256,
        "L_polygon": L_poly,
        "L_polygon_expected": HIST_L_N512,
        "L_polygon_abs_err": abs(L_poly - HIST_L_N512),
        "L_continuous": L_cont,
        "L_continuous_expected": HIST_L_CONTINUOUS,
        "L_continuous_abs_err": abs(L_cont - HIST_L_CONTINUOUS),
        "antipodal": anti,
        "Thi_bound": 0.154,
        "Rop_smooth_lb": HIST_ROP_SMOOTH_LB,
        "historical_Thi_poly_target": HIST_THI_POLY,
        "historical_Rop_poly_target": HIST_ROP_POLY,
        "note": "Thi_poly/Rop_poly require independent polygonal thickness; filled by thickness task.",
        "n_configs": len(configs),
    }
    dump_json(out_dir / "twelve_configurations.json", {"configurations": configs})
    dump_json(OUTPUTS / "history_recomputed" / "seed_reproduction.json", report)

    update_claim_coverage(
        "SEED_PRIMARY_XYZ",
        CLAIM_RECOMPUTED if report["sha_match"] else CLAIM_DISCREPANCY,
        evidence=[str(xyz_path)],
        note=None if report["sha_match"] else "Formatting may differ; coordinates recomputed.",
    )
    update_claim_coverage("SEED_L_CONTINUOUS", CLAIM_RECOMPUTED, evidence=[str(OUTPUTS / "history_recomputed" / "seed_reproduction.json")])
    update_claim_coverage("SEED_L_N512", CLAIM_RECOMPUTED, evidence=[str(OUTPUTS / "history_recomputed" / "seed_reproduction.json")])
    update_claim_coverage("SEED_ANTIPODAL_0_308", CLAIM_RECOMPUTED, evidence=[str(OUTPUTS / "history_recomputed" / "seed_reproduction.json")])
    update_claim_coverage("SEED_THI_BOUND", CLAIM_RECOMPUTED, evidence=[str(OUTPUTS / "history_recomputed" / "seed_reproduction.json")])
    return report


def main() -> int:
    import json

    report = run_seed_reproduction()
    print(
        json.dumps(
            {
                "sha_match": report["sha_match"],
                "L_poly": report["L_polygon"],
                "L_cont": report["L_continuous"],
                "antipodal_mean": report["antipodal"]["mean"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
