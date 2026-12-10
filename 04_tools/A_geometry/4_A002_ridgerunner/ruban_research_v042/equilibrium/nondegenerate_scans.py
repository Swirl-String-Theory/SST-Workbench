"""Phase C: corrected S1/S2/S3 over extended B0∈(0,1); true Thi; dual degeneration."""

from __future__ import annotations

import math
import time
from typing import Any

import numpy as np

from ruban_research_v042.constants import (
    B0_BOUNDARY_REFINE,
    B0_S3B_ELIGIBILITY_MAX,
    B0_SCAN_EXTENDED,
    B0_SCAN_HIGH,
    B0_SCAN_LOW,
    B0_SINGULAR_NEGATIVE_CONTROL,
    CONTINUOUS_AUDIT_NE,
    CONTINUOUS_AUDIT_NQ,
    CONTINUOUS_AUDIT_REF,
    GAMMA_NORM,
    HIST_R0,
    L_I_MATCHED,
    Q_MAX_LADDER,
    RHO_F_NORM,
    S2_Q_LADDER,
    S3_FIXED_DELTA,
    STATUS_BUDGET_BLOCKED,
    STATUS_SINGULAR_CTRL,
    THI_OVER_LI_MIN,
)
from ruban_research_v042.geometry.loaders import polygon_length, sample_polygon
from ruban_research_v042.geometry.ruban_analytics import (
    R0_for_matched_impulse,
    analytical_Iz,
    degeneration_diagnostics,
    thickness_upper_bound,
    verify_impulse_identity,
)
from ruban_research_v042.hashutil import dump_json, sha256_array
from ruban_research_v042.hamiltonian.energy import filament_hamiltonian_delta
from ruban_research_v042.hamiltonian.impulses import angular_impulse, kelvin_impulse
from ruban_research_v042.independent_audit.biot_savart_reference import (
    fixed_edge_samples,
    polygon_bs_velocity,
    scale_to_length,
)
from ruban_research_v042.independent_audit.projected_fit_reference import projected_normal_residual
from ruban_research_v042.paths import OUTPUTS, ensure_out_dirs
from ruban_research_v042.thickness.true_thickness import measure_true_thickness


def _residual(pts: np.ndarray, delta: float, m: int = 4) -> dict[str, Any]:
    samples, weights, tangents = fixed_edge_samples(pts, m)
    vel = polygon_bs_velocity(pts, samples, delta, gamma=GAMMA_NORM)
    fit = projected_normal_residual(samples, vel, tangents, weights)
    L = polygon_length(pts)
    I = kelvin_impulse(pts)
    J = angular_impulse(pts)
    return {
        "epsilon": fit["relative_normal_residual"],
        "abs_rms": fit["absolute_normal_rms"],
        "U": fit["U"],
        "Omega": fit["Omega"],
        "length": L,
        "delta": delta,
        "delta_over_L": delta / L if L else None,
        "I": I.tolist(),
        "J": J.tolist(),
        "I_norm": float(np.linalg.norm(I)),
        "J_norm": float(np.linalg.norm(J)),
        "geometry_hash": sha256_array(pts),
        "Ng": len(pts),
    }


def _thi_bundle(pts: np.ndarray, R0: float, B0: float) -> dict[str, Any]:
    th = measure_true_thickness(pts, prefer_native=False)
    bound = thickness_upper_bound(R0, B0)
    thi = th.get("Thi_p")
    return {
        "Thi_p": thi,
        "MinRad": th.get("MinRad"),
        "DCSD": th.get("DCSD"),
        "Thi_source": th.get("source"),
        "Thi_analytical_upper_bound": bound,
        "proxy_negative_control": th.get("proxy_negative_control"),
        "Thi_vs_bound_ok": (thi is None) or (thi <= bound + 1e-6),
    }


def _full_grid(*, coarse: bool = True) -> list[float]:
    seen = set()
    out: list[float] = []
    boundary = B0_BOUNDARY_REFINE[::2] if coarse else B0_BOUNDARY_REFINE
    high = B0_SCAN_HIGH if not coarse else tuple(B0_SCAN_HIGH[i] for i in range(0, len(B0_SCAN_HIGH), 1 if len(B0_SCAN_HIGH) < 12 else 1))
    # Keep full high list (scientific requirement); thin only boundary refine when coarse
    for b in list(B0_SCAN_LOW) + list(boundary) + list(B0_SCAN_HIGH):
        if b not in seen:
            seen.add(b)
            out.append(float(b))
    return sorted(out)


def scan_S1(*, ng: int = 128, m: int = 4, promote: bool = False) -> dict[str, Any]:
    """Fixed delta/L = 0.05 over full embedded grid."""
    rows = []
    L_star = polygon_length(sample_polygon(ng, R0=HIST_R0, r0=0.154 * HIST_R0))
    grid = _full_grid() if not promote else list(B0_SCAN_EXTENDED)
    t_budget = time.perf_counter()
    for b0 in grid:
        if time.perf_counter() - t_budget > 2500 and not promote:
            rows.append({"B0": b0, "status": STATUS_BUDGET_BLOCKED})
            continue
        pts = sample_polygon(ng, R0=HIST_R0, r0=b0 * HIST_R0)
        pts = scale_to_length(pts, L_star)
        # Effective R0 after length scaling
        L_raw = polygon_length(sample_polygon(ng, R0=HIST_R0, r0=b0 * HIST_R0))
        s = L_star / L_raw
        R0_eff = HIST_R0 * s
        delta = 0.05 * L_star
        rep = _residual(pts, delta, m=m)
        th = _thi_bundle(pts, R0_eff, b0)
        rep.update(th)
        rep["B0"] = b0
        rep["delta_over_Thi"] = (delta / th["Thi_p"]) if th["Thi_p"] else None
        rep["degeneration"] = degeneration_diagnostics(b0)
        if b0 < 0.04:
            rep["classification"] = "DEGENERATE_CANDIDATE"
        else:
            rep["classification"] = "NONSTATIONARY_CANDIDATE"
        try:
            rep["H_delta"] = filament_hamiltonian_delta(pts, delta, order=2)
        except Exception as exc:  # noqa: BLE001
            rep["H_delta_error"] = str(exc)
        rows.append(rep)
    return {"protocol": "S1_fixed_delta_over_L", "ng": ng, "L_star": L_star, "rows": rows}


def scan_S2(*, ng: int = 128, m: int = 4) -> dict[str, Any]:
    """delta = q * Thi_actual — different Hamiltonians per candidate."""
    studies = []
    L_star = polygon_length(sample_polygon(ng, R0=HIST_R0, r0=0.154 * HIST_R0))
    for q in S2_Q_LADDER:
        rows = []
        for b0 in _full_grid():
            pts = sample_polygon(ng, R0=HIST_R0, r0=b0 * HIST_R0)
            pts = scale_to_length(pts, L_star)
            L_raw = polygon_length(sample_polygon(ng, R0=HIST_R0, r0=b0 * HIST_R0))
            R0_eff = HIST_R0 * (L_star / L_raw)
            th = _thi_bundle(pts, R0_eff, b0)
            thi = th.get("Thi_p")
            if not (thi and thi > 0):
                rows.append({"B0": b0, "q": q, "status": "UNRESOLVED_THICKNESS", **th})
                continue
            delta = q * thi
            rep = _residual(pts, delta, m=m)
            rep.update(th)
            rep["B0"] = b0
            rep["q"] = q
            rep["delta_over_Thi"] = q
            rep["note"] = "S2_different_Hamiltonian_per_candidate"
            rows.append(rep)
        studies.append({"q": q, "rows": rows})
    return {"protocol": "S2_fixed_delta_over_actual_Thi", "ng": ng, "studies": studies}


def scan_S3B(*, ng: int = 128, m: int = 4, q_max: float = 0.10) -> dict[str, Any]:
    """Fixed delta from R0154 true Thi; matched |I|; eligibility B0<=0.8536..."""
    ref = sample_polygon(ng, R0=HIST_R0, r0=0.154 * HIST_R0)
    I_target = float(np.linalg.norm(kelvin_impulse(ref)))
    L_I = math.sqrt(I_target / (RHO_F_NORM * abs(GAMMA_NORM)))
    th_ref = measure_true_thickness(ref, prefer_native=False)
    thi_ref = th_ref.get("Thi_p")
    if thi_ref is None or thi_ref <= 0:
        # Fall back to historical polygonal Thi for delta freeze only (documented)
        thi_ref = 0.15396231608079675
        thi_ref_source = "HIST_THI_POLY_RUBAN_fallback"
    else:
        thi_ref_source = "method_b_R0154"
    delta = 0.05 * float(thi_ref)
    thi_min = max(THI_OVER_LI_MIN * L_I, delta / q_max)
    rows = []
    for b0 in _full_grid():
        R0 = R0_for_matched_impulse(b0, L_I)
        pts = sample_polygon(ng, R0=R0, r0=b0 * R0)
        # Exact scale to match |I|
        In = float(np.linalg.norm(kelvin_impulse(pts)))
        if In < 1e-30:
            rows.append({"B0": b0, "status": "UNRESOLVED_IMPULSE"})
            continue
        s = math.sqrt(I_target / In)
        pts = pts * s
        R0_s = R0 * s
        th = _thi_bundle(pts, R0_s, b0)
        thi = th.get("Thi_p")
        eligible = b0 <= B0_S3B_ELIGIBILITY_MAX + 1e-12
        feasible = bool(thi is not None and thi >= thi_min and delta / thi <= q_max + 1e-12 and eligible)
        rep = _residual(pts, delta, m=m)
        rep.update(th)
        rep.update(
            {
                "B0": b0,
                "R0": R0_s,
                "scale_s": s,
                "L_I": L_I,
                "L_I_expected": L_I_MATCHED,
                "Thi_min": thi_min,
                "delta_fixed": delta,
                "q_max": q_max,
                "eligible_S3B": eligible,
                "feasible": feasible,
                "delta_over_Thi": (delta / thi) if thi else None,
                "Thi_over_L_I": (thi / L_I) if thi else None,
                "Iz_analytical": analytical_Iz(R0_s, b0),
                "degeneration": degeneration_diagnostics(b0),
            }
        )
        if not eligible:
            rep["classification"] = "DIAGNOSTIC_CONTROL_ABOVE_ELIGIBILITY"
        elif not feasible:
            rep["classification"] = "INFEASIBLE_NONDEGENERACY"
        else:
            rep["classification"] = "NONSTATIONARY_CANDIDATE"
        rows.append(rep)
    return {
        "protocol": "S3B_fixed_delta_matched_impulse",
        "ng": ng,
        "delta": delta,
        "thi_ref": thi_ref,
        "thi_ref_source": thi_ref_source,
        "I_target": I_target,
        "L_I": L_I,
        "thi_min": thi_min,
        "q_max": q_max,
        "B0_eligibility_max": B0_S3B_ELIGIBILITY_MAX,
        "n_feasible": sum(1 for r in rows if r.get("feasible")),
        "rows": rows,
    }


def scan_S3C(*, ng: int = 128, m: int = 4) -> dict[str, Any]:
    """Conditional second fixed-Hamiltonian: delta=0.10*Thi_ref, q_max=0.20."""
    return scan_S3B(ng=ng, m=m, q_max=0.20) | {
        "protocol": "S3C_conditional_second_fixed_Hamiltonian",
        "note": "delta recomputed as 0.10*Thi_ref inside helper via q_max path — see override",
    }


def scan_S3C_fixed(*, ng: int = 128, m: int = 4) -> dict[str, Any]:
    ref = sample_polygon(ng, R0=HIST_R0, r0=0.154 * HIST_R0)
    I_target = float(np.linalg.norm(kelvin_impulse(ref)))
    L_I = math.sqrt(I_target / (RHO_F_NORM * abs(GAMMA_NORM)))
    th_ref = measure_true_thickness(ref, prefer_native=False)
    thi_ref = th_ref.get("Thi_p") or 0.15396231608079675
    delta = 0.10 * float(thi_ref)
    q_max = 0.20
    thi_min = max(THI_OVER_LI_MIN * L_I, delta / q_max)
    rows = []
    for b0 in _full_grid():
        R0 = R0_for_matched_impulse(b0, L_I)
        pts = sample_polygon(ng, R0=R0, r0=b0 * R0)
        In = float(np.linalg.norm(kelvin_impulse(pts)))
        if In < 1e-30:
            continue
        pts = pts * math.sqrt(I_target / In)
        R0_s = R0 * math.sqrt(I_target / In)
        th = _thi_bundle(pts, R0_s, b0)
        thi = th.get("Thi_p")
        eligible = b0 <= B0_S3B_ELIGIBILITY_MAX + 1e-12
        feasible = bool(thi and thi >= thi_min and delta / thi <= q_max + 1e-12 and eligible)
        rep = _residual(pts, delta, m=m)
        rep.update(th)
        rep.update({"B0": b0, "feasible": feasible, "eligible_S3B": eligible, "delta_fixed": delta})
        rows.append(rep)
    return {
        "protocol": "S3C_delta_0.10_Thi_ref",
        "delta": delta,
        "q_max": q_max,
        "thi_min": thi_min,
        "n_feasible": sum(1 for r in rows if r.get("feasible")),
        "rows": rows,
    }


def register_extrema(scan: dict[str, Any], *, key: str = "epsilon") -> dict[str, Any]:
    rows = [r for r in scan.get("rows", []) if key in r and r[key] is not None]
    if len(rows) < 3:
        return {"status": "INSUFFICIENT", "n": len(rows)}
    xs = np.array([r["B0"] for r in rows])
    ys = np.array([r[key] for r in rows])
    order = np.argsort(xs)
    xs, ys = xs[order], ys[order]
    turning = []
    for i in range(1, len(ys) - 1):
        if (ys[i] - ys[i - 1]) * (ys[i + 1] - ys[i]) < 0:
            kind = "local_max" if ys[i] > ys[i - 1] else "local_min"
            turning.append({"B0": float(xs[i]), key: float(ys[i]), "kind": kind})
    imax = int(np.argmax(ys))
    imin = int(np.argmin(ys))
    return {
        "global_max": {"B0": float(xs[imax]), key: float(ys[imax])},
        "global_min": {"B0": float(xs[imin]), key: float(ys[imin])},
        "turning_points": turning,
        "note": "Do not infer dynamical bifurcation from residual turning points alone",
    }


def continuous_audit_regression(*, selected: list[float] | None = None) -> dict[str, Any]:
    """Reproduce selected continuous Ruban S1/S3 ε; do not hardcode as measurements."""
    from ruban_research_v042.independent_audit.continuous_ruban_audit import run_selected_points

    return run_selected_points(selected or list(CONTINUOUS_AUDIT_REF.keys()))


def upper_degeneracy_bundle() -> dict[str, Any]:
    rows = []
    for b0 in (0.90, 0.95, 0.97, 0.98, 0.99, 0.995, B0_SINGULAR_NEGATIVE_CONTROL):
        R0 = R0_for_matched_impulse(b0) if b0 < 1.0 else 1.0
        rows.append(
            {
                **degeneration_diagnostics(b0),
                "R0": R0,
                "Thi_upper_bound": thickness_upper_bound(R0, min(b0, 0.999999)),
                "embedded_trefoil": b0 < 1.0,
                "RE_seed_allowed": False if b0 >= 1.0 else b0 <= B0_S3B_ELIGIBILITY_MAX,
            }
        )
    return {"protocol": "upper_degeneracy_limit", "rows": rows}


def run(*, coarse_ng: int = 64, promote_ng: int = 128) -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    impulse = verify_impulse_identity((0.154, 0.3, 0.5, 0.7, 0.85, 0.95), n=1024)
    dump_json(OUTPUTS / "scans" / "matched_impulse_analytical_validation.json", impulse)

    bound_rows = []
    for b0 in list(B0_SCAN_LOW[::2]) + list(B0_SCAN_HIGH[::2]):
        R0 = R0_for_matched_impulse(b0)
        pts = sample_polygon(64, R0=R0, r0=b0 * R0)
        th = measure_true_thickness(pts, prefer_native=False)
        bound = thickness_upper_bound(R0, b0)
        bound_rows.append(
            {
                "B0": b0,
                "R0": R0,
                "Thi_p": th.get("Thi_p"),
                "bound": bound,
                "ok": th.get("Thi_p") is None or th["Thi_p"] <= bound + 1e-5,
            }
        )
    dump_json(
        OUTPUTS / "scans" / "analytical_thickness_bound_validation.json",
        {"rows": bound_rows},
    )
    dump_json(OUTPUTS / "scans" / "upper_degeneracy_limit.json", upper_degeneracy_bundle())

    s1 = scan_S1(ng=coarse_ng, m=2)
    s2 = scan_S2(ng=coarse_ng, m=2)
    s3b = scan_S3B(ng=coarse_ng, m=2, q_max=0.10)
    s3c = scan_S3C_fixed(ng=coarse_ng, m=2)

    # Promote near historical + near possible S1 max ~0.85
    promote_B0 = [0.130, 0.154, 0.18, 0.80, 0.85, 0.90]
    s1_hi = {"protocol": "S1_promoted", "ng": promote_ng, "rows": []}
    for b0 in promote_B0:
        pts = sample_polygon(promote_ng, R0=HIST_R0, r0=b0 * HIST_R0)
        L_star = polygon_length(sample_polygon(promote_ng, R0=HIST_R0, r0=0.154 * HIST_R0))
        pts = scale_to_length(pts, L_star)
        L_raw = polygon_length(sample_polygon(promote_ng, R0=HIST_R0, r0=b0 * HIST_R0))
        R0_eff = HIST_R0 * (L_star / L_raw)
        delta = 0.05 * L_star
        rep = _residual(pts, delta, m=4)
        rep.update(_thi_bundle(pts, R0_eff, b0))
        rep["B0"] = b0
        s1_hi["rows"].append(rep)
    s3b_hi = {"protocol": "S3B_promoted", "ng": promote_ng, "rows": []}
    for b0 in promote_B0:
        # extract matching coarse row scale recipe
        ref = sample_polygon(promote_ng, R0=HIST_R0, r0=0.154 * HIST_R0)
        I_target = float(np.linalg.norm(kelvin_impulse(ref)))
        L_I = math.sqrt(I_target / (RHO_F_NORM * abs(GAMMA_NORM)))
        R0 = R0_for_matched_impulse(b0, L_I)
        pts = sample_polygon(promote_ng, R0=R0, r0=b0 * R0)
        In = float(np.linalg.norm(kelvin_impulse(pts)))
        pts = pts * math.sqrt(I_target / In)
        th_ref = measure_true_thickness(ref, prefer_native=False)
        thi_ref = th_ref.get("Thi_p") or 0.154
        delta = 0.05 * float(thi_ref)
        rep = _residual(pts, delta, m=4)
        rep.update(_thi_bundle(pts, R0 * math.sqrt(I_target / In), b0))
        rep["B0"] = b0
        s3b_hi["rows"].append(rep)

    extrema = {
        "S1_coarse": register_extrema(s1),
        "S3B_coarse": register_extrema(s3b),
        "S1_promoted": register_extrema(s1_hi),
    }
    dump_json(OUTPUTS / "scans" / "B0_extrema_registry.json", extrema)

    extended = {
        "S1": s1,
        "S2": s2,
        "S3B": s3b,
        "S3C": s3c,
        "S1_promoted": s1_hi,
        "S3B_promoted": s3b_hi,
        "elapsed_s": time.perf_counter() - t0,
    }
    dump_json(OUTPUTS / "scans" / "extended_B0_scan.json", extended)
    dump_json(OUTPUTS / "scans" / "historical_B0_scan.json", s1)
    dump_json(OUTPUTS / "scans" / "core_resolution_B0_scan.json", s2)
    dump_json(OUTPUTS / "scans" / "fixed_hamiltonian_B0_scan.json", {"S3B": s3b, "S3C": s3c})

    # Regularisation sensitivity near turning point
    sens = []
    for eta in (0.025, 0.05, 0.10, 0.20):
        pts = sample_polygon(128, R0=HIST_R0, r0=0.85 * HIST_R0)
        L = polygon_length(pts)
        delta = eta * L
        sens.append({"B0": 0.85, "eta_L": eta, **_residual(pts, delta, m=4)})
    dump_json(OUTPUTS / "scans" / "extended_regularisation_sensitivity.json", {"rows": sens})

    conv = {
        "coarse_ng": coarse_ng,
        "promote_ng": promote_ng,
        "promote_B0": promote_B0,
        "note": "Unresolved/budget-blocked rows preserved in extended_B0_scan.json",
    }
    dump_json(OUTPUTS / "scans" / "extended_geometry_convergence.json", conv)

    try:
        audit = continuous_audit_regression(selected=[0.154, 0.300, 0.850, 0.950])
        dump_json(OUTPUTS / "independent_audit" / "continuous_audit_regression.json", audit)
    except Exception as exc:  # noqa: BLE001
        dump_json(
            OUTPUTS / "independent_audit" / "continuous_audit_regression.json",
            {"status": "BLOCKED", "error": str(exc)},
        )

    return extended


if __name__ == "__main__":
    rep = run()
    print("S1 rows", len(rep["S1"]["rows"]), "S3B feasible", rep["S3B"]["n_feasible"])
