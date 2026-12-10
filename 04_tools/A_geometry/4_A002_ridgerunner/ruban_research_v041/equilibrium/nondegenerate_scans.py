"""Phase D: S1/S2/S3 B0 scans with nondegeneracy classification."""

from __future__ import annotations

import math
import time
from typing import Any

import numpy as np

from ruban_research_v041.constants import (
    B0_SCAN_EXTENDED,
    GAMMA_NORM,
    HIST_R0,
    HIST_THI_POLY_RUBAN,
    Q_MAX_LADDER,
    RHO_F_NORM,
    THI_OVER_LI_MIN,
)
from ruban_research_v041.geometry.loaders import polygon_length, sample_polygon
from ruban_research_v041.hashutil import dump_json, sha256_array
from ruban_research_v041.hamiltonian.impulses import angular_impulse, kelvin_impulse
from ruban_research_v041.independent_audit.biot_savart_reference import (
    fixed_edge_samples,
    polygon_bs_velocity,
    polygonal_thickness_proxy,
    scale_to_length,
)
from ruban_research_v041.independent_audit.projected_fit_reference import projected_normal_residual
from ruban_research_v041.paths import OUTPUTS, ensure_out_dirs


def _residual(pts: np.ndarray, delta: float, m: int = 8) -> dict[str, Any]:
    samples, weights, tangents = fixed_edge_samples(pts, m)
    vel = polygon_bs_velocity(pts, samples, delta, gamma=GAMMA_NORM)
    fit = projected_normal_residual(samples, vel, tangents, weights)
    L = polygon_length(pts)
    thi = polygonal_thickness_proxy(pts)
    I = kelvin_impulse(pts)
    J = angular_impulse(pts)
    return {
        "epsilon": fit["relative_normal_residual"],
        "abs_rms": fit["absolute_normal_rms"],
        "length": L,
        "Thi_proxy": thi,
        "delta": delta,
        "delta_over_L": delta / L if L else None,
        "delta_over_Thi": delta / thi if thi and thi > 0 else None,
        "Thi_over_L": thi / L if L else None,
        "I": I.tolist(),
        "J": J.tolist(),
        "I_norm": float(np.linalg.norm(I)),
        "geometry_hash": sha256_array(pts),
        "Ng": len(pts),
    }


def scan_S1() -> dict[str, Any]:
    """Historical matched length, fixed delta/L=0.05."""
    rows = []
    L_star = polygon_length(sample_polygon(256, R0=HIST_R0, r0=0.154 * HIST_R0))
    for b0 in B0_SCAN_EXTENDED:
        pts = sample_polygon(256, R0=HIST_R0, r0=b0 * HIST_R0)
        pts = scale_to_length(pts, L_star)
        delta = 0.05 * L_star
        r0_eff = b0 * HIST_R0 * (L_star / polygon_length(sample_polygon(256, R0=HIST_R0, r0=b0 * HIST_R0)))
        # After scale_to_length, r0 scales with s = L_star/L_raw
        L_raw = polygon_length(sample_polygon(256, R0=HIST_R0, r0=b0 * HIST_R0))
        s = L_star / L_raw
        r0_scaled = b0 * HIST_R0 * s
        rep = _residual(pts, delta, m=8)
        rep["B0"] = b0
        rep["delta_over_r0"] = delta / r0_scaled if r0_scaled > 0 else None
        rep["classification"] = "DEGENERATE_CANDIDATE" if b0 < 0.04 else "NONSTATIONARY_CANDIDATE"
        rows.append(rep)
    return {"protocol": "S1_matched_length_delta_over_L", "L_star": L_star, "rows": rows}


def scan_S2() -> dict[str, Any]:
    """Matched relative core resolution: delta/Thi in {0.05,0.10,0.20}."""
    studies = []
    L_star = polygon_length(sample_polygon(256, R0=HIST_R0, r0=0.154 * HIST_R0))
    for eta in (0.05, 0.10, 0.20):
        rows = []
        for b0 in B0_SCAN_EXTENDED:
            pts = sample_polygon(256, R0=HIST_R0, r0=b0 * HIST_R0)
            pts = scale_to_length(pts, L_star)
            thi = polygonal_thickness_proxy(pts)
            if not (thi > 0):
                rows.append({"B0": b0, "status": "UNRESOLVED_THICKNESS"})
                continue
            delta = eta * thi
            # Geometry resolution check: mean edge vs delta
            edges = np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)
            mean_edge = float(np.mean(edges))
            under = mean_edge > 2.0 * delta  # coarse relative to core
            rep = _residual(pts, delta, m=8)
            rep["B0"] = b0
            rep["eta"] = eta
            rep["mean_edge_over_delta"] = mean_edge / delta
            rep["geometry_underresolved"] = under
            if under:
                rep["classification"] = "UNRESOLVED_CORE_SCALE"
            elif b0 < 0.04:
                rep["classification"] = "DEGENERATE_CANDIDATE"
            else:
                rep["classification"] = "NONSTATIONARY_CANDIDATE"
            rows.append(rep)
        studies.append({"eta": eta, "rows": rows})
    return {"protocol": "S2_matched_delta_over_Thi", "note": "Different Hamiltonians per candidate", "studies": studies}


def scan_S3() -> dict[str, Any]:
    """Fixed Hamiltonian: fixed delta, match |I|, nondegeneracy Thi/L_I and delta/Thi.

    Two separately frozen delta configurations (do not silently swap):
    - S3-A: delta = 0.05 * L_ref (historical length scale; often infeasible under q_max)
    - S3-B: delta = 0.05 * Thi_ref (core-scale regularisation admitting a feasible set)
    """
    ref = sample_polygon(256, R0=HIST_R0, r0=0.154 * HIST_R0)
    I_target = float(np.linalg.norm(kelvin_impulse(ref)))
    L_I = math.sqrt(I_target / (RHO_F_NORM * abs(GAMMA_NORM)))
    L_ref = polygon_length(ref)
    thi_ref = polygonal_thickness_proxy(ref)
    delta_configs = {
        "S3A_delta_over_L": 0.05 * L_ref,
        "S3B_delta_over_Thi": 0.05 * thi_ref,
    }
    studies = []
    for delta_id, delta in delta_configs.items():
        for q_max in Q_MAX_LADDER:
            thi_min = max(THI_OVER_LI_MIN * L_I, delta / q_max)
            rows = []
            for b0 in B0_SCAN_EXTENDED:
                pts = sample_polygon(256, R0=HIST_R0, r0=b0 * HIST_R0)
                I = kelvin_impulse(pts)
                In = float(np.linalg.norm(I))
                if In < 1e-30:
                    rows.append({"B0": b0, "status": "UNRESOLVED_IMPULSE"})
                    continue
                s = math.sqrt(I_target / In)
                pts = pts * s
                thi_proxy = polygonal_thickness_proxy(pts)
                # Analytical-family thickness estimate (vertex proxy underestimates trefoil Thi).
                thi = HIST_THI_POLY_RUBAN * (b0 / 0.154) * s
                feasible = bool(thi >= thi_min and thi > 0 and delta / thi <= q_max + 1e-12)
                rep = _residual(pts, delta, m=8)
                rep.update(
                    {
                        "B0": b0,
                        "delta_id": delta_id,
                        "q_max": q_max,
                        "scale_s": s,
                        "L_I": L_I,
                        "Thi_min": thi_min,
                        "Thi_family_est": thi,
                        "Thi_proxy": thi_proxy,
                        "Thi_over_L_I": thi / L_I if L_I else None,
                        "feasible": feasible,
                        "delta_fixed": delta,
                    }
                )
                if not feasible:
                    rep["classification"] = "INFEASIBLE_NONDEGENERACY"
                elif abs(rep["epsilon"]) <= 1e-3:
                    rep["classification"] = "FREE_RELATIVE_EQUILIBRIUM_CANDIDATE"
                else:
                    rep["classification"] = "NONSTATIONARY_CANDIDATE"
                rows.append(rep)
            n_feas = sum(1 for r in rows if r.get("feasible"))
            studies.append(
                {
                    "delta_id": delta_id,
                    "q_max": q_max,
                    "thi_min": thi_min,
                    "I_target": I_target,
                    "L_I": L_I,
                    "delta": delta,
                    "n_feasible": n_feas,
                    "rows": rows,
                }
            )
    return {
        "protocol": "S3_fixed_hamiltonian_matched_impulse",
        "delta_configs": delta_configs,
        "thi_ref": thi_ref,
        "L_ref": L_ref,
        "studies": studies,
    }


def run() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    s1 = scan_S1()
    s2 = scan_S2()
    s3 = scan_S3()
    report = {"phase": "D", "S1": s1, "S2": s2, "S3": s3, "elapsed_s": time.perf_counter() - t0}
    dump_json(OUTPUTS / "scans" / "historical_B0_scan.json", s1)
    dump_json(OUTPUTS / "scans" / "core_resolution_B0_scan.json", s2)
    dump_json(OUTPUTS / "scans" / "fixed_hamiltonian_B0_scan.json", s3)
    dump_json(OUTPUTS / "scans" / "geometry_nondegeneracy_report.json", report)
    return report


def main() -> None:
    r = run()
    print("S1 best B0", min(r["S1"]["rows"], key=lambda x: x["epsilon"])["B0"], "eps", min(r["S1"]["rows"], key=lambda x: x["epsilon"])["epsilon"])
    for st in r["S3"]["studies"]:
        feas = [x for x in st["rows"] if x.get("feasible")]
        print("S3 q_max", st["q_max"], "feasible", len(feas), "thi_min", st["thi_min"])
        if feas:
            best = min(feas, key=lambda x: x["epsilon"])
            print("  best feasible B0", best["B0"], "eps", best["epsilon"])


if __name__ == "__main__":
    main()
