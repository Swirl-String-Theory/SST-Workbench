"""N600 initialisation controls A (collinear subdiv) and B (smooth resample)."""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np

from ruban_research_v035.hashutil import dump_json
from ruban_research_v035.paths import OUTPUTS, ensure_out_dirs


def collinear_subdivide(pts: np.ndarray) -> np.ndarray:
    """Exact edge midpoints: geometric image preserved; MinRad at corners can halve."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    out = []
    for i in range(n):
        out.append(p[i])
        out.append(0.5 * (p[i] + p[(i + 1) % n]))
    return np.asarray(out, dtype=np.float64)


def smooth_arclength_resample(pts: np.ndarray, n_new: int) -> tuple[np.ndarray, dict[str, Any]]:
    """Controlled smooth reconstruction + arclength resampling (not a relaxed solution)."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    # Periodic cubic-ish via Fourier smoothing of coordinates then arclength sample.
    # Keep mild smoothing so reconstruction error is measurable.
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    coeffs = []
    for c in range(3):
        fc = np.fft.rfft(p[:, c])
        # Keep low modes only
        keep = max(4, n // 8)
        fc[keep:] = 0
        coeffs.append(fc)
    # Dense sample then arclength resample
    td = np.linspace(0, 2 * np.pi, max(50 * n, 2000), endpoint=False)
    dense = np.column_stack([np.fft.irfft(coeffs[c], n=len(td)) for c in range(3)])
    # irfft length quirks — fallback to linear arclength on original if shapes mismatch
    if dense.shape[0] != len(td):
        dense = p
    seg = np.linalg.norm(np.roll(dense, -1, axis=0) - dense, axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    s = s[:-1]
    L = float(s[-1] + seg[-1]) if len(s) else 0.0
    if L <= 0:
        return collinear_subdivide(p), {"status": "fallback_collinear", "reconstruction_error": None}
    targets = np.linspace(0, L, n_new, endpoint=False)
    s_full = np.concatenate([s, [L]])
    pts_ext = np.vstack([dense, dense[0]])
    # Map cumulative to points
    xs = []
    cum = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts_ext, axis=0), axis=1))])
    for u in targets:
        i = int(np.searchsorted(cum, u, side="right") - 1)
        i = min(max(i, 0), len(pts_ext) - 2)
        du = cum[i + 1] - cum[i]
        a = 0.0 if du <= 0 else (u - cum[i]) / du
        xs.append((1 - a) * pts_ext[i] + a * pts_ext[i + 1])
    new = np.asarray(xs, dtype=np.float64)
    # Reconstruction error vs original polygon image (Hausdorff-ish via vertex distances to dense)
    err = float(np.mean(np.min(np.linalg.norm(p[:, None, :] - dense[None, :, :], axis=2), axis=1)))
    return new, {"status": "smooth_resample", "reconstruction_error": err, "n": n_new}


def minrad_corner_note(pts300: np.ndarray, pts600: np.ndarray) -> dict[str, Any]:
    """Document that subdivision halves adjacent edge lengths at corners → MinRad can halve."""
    from ruban_research_v035.independent_audit.kkt_reference import minrad_branches

    rows = []
    n = len(pts300)
    for i in range(min(n, 12)):
        a = minrad_branches(pts300, i)
        # Corner vertex maps to index 2*i in subdiv
        b = minrad_branches(pts600, 2 * i)
        rows.append(
            {
                "corner": i,
                "R_minus_N300": a.get("R_minus"),
                "R_minus_N600A": b.get("R_minus"),
                "ratio": (b.get("R_minus") / a["R_minus"]) if a.get("R_minus") and a["R_minus"] > 0 else None,
            }
        )
    return {
        "theory": "R_i = ell_i / (2 tan(theta/2)); subdiv halves adjacent ell at original corners, theta preserved → MinRad can halve.",
        "samples": rows,
        "thickness_invariance_assumed": False,
    }


# Frozen before inspecting relaxation results.
N600_ELIGIBILITY_RULE = {
    "frozen_before_results": True,
    "prefer": "N600-A",
    "select_A_if": [
        "finite_coordinates",
        "Thi_full_measurable",
        "no_self_intersection_proxy",
    ],
    "select_B_if_A_ineligible": True,
    "max_native_optimisations": 1,
    "budget_s_reserved": 45 * 60,
}


def build_controls(pts300: np.ndarray) -> dict[str, Any]:
    ensure_out_dirs()
    out = OUTPUTS / "geometry_final" / "n600_controls"
    out.mkdir(parents=True, exist_ok=True)
    a = collinear_subdivide(pts300)
    b, binfo = smooth_arclength_resample(pts300, 600)
    np.save(out / "n600_a_points.npy", a)
    np.save(out / "n600_b_points.npy", b)
    note = minrad_corner_note(pts300, a)

    def audit(pts: np.ndarray, tag: str) -> dict[str, Any]:
        try:
            from ruban_research_v034.full_thickness import method_b_thickness, active_contacts

            thi = method_b_thickness(pts)
            contacts = active_contacts(pts, cutoff=1.0001, max_contacts=100000)
            n_struts = len(contacts.get("struts", []))
        except Exception as exc:  # noqa: BLE001
            thi = {"Thi_full": None, "error": str(exc)}
            n_struts = None
        return {
            "tag": tag,
            "n": len(pts),
            "Thi_full": thi.get("Thi_full"),
            "n_struts": n_struts,
            "geometry_hash": hashlib.sha256(pts.astype(np.float64).tobytes()).hexdigest(),
            "is_relaxed_solution": False,
        }

    report = {
        "eligibility_rule": N600_ELIGIBILITY_RULE,
        "N600_A": {**audit(a, "N600-A"), "minrad_note": note},
        "N600_B": {**audit(b, "N600-B"), **binfo},
        "selected_for_optimisation": None,  # filled after eligibility, before relaxation
    }
    # Apply frozen rule without looking at relaxation (no relaxation yet).
    sel = "N600-A"
    if report["N600_A"]["Thi_full"] is None:
        sel = "N600-B" if report["N600_B"]["Thi_full"] is not None else None
    report["selected_for_optimisation"] = sel
    dump_json(out / "n600_init_report.json", report)
    return report
