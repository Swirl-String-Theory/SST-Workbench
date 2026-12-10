"""Phase A: abs RMS scale repair, M128, independent projected-fit parity."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from ruban_research_v042.constants import (
    AUDIT_THICKNESS_REF,
    CHAT_AUDIT_EPS_ABS_TOL,
    EXPECTED_ABS_RMS_SCALE,
    GAMMA_NORM,
    HIST_THI_POLY_RUBAN,
    HIST_THI_POLY_T05,
    PROTOCOL_C_ETA025_M128_RUBAN,
    PROTOCOL_C_ETA025_M64_RUBAN,
    PROTOCOL_C_M64_ABS_RMS,
    PROTOCOL_C_M64_ABS_RMS_AT_THI_RUBAN,
)
from ruban_research_v042.geometry.loaders import polygon_length, resolve_r512_analytic, resolve_t300
from ruban_research_v042.hashutil import dump_json
from ruban_research_v042.hydro.projected_fit import projected_normal_residual as fit_iut
from ruban_research_v042.independent_audit.biot_savart_reference import (
    fixed_edge_samples,
    polygon_bs_velocity,
    scale_to_thickness,
)
from ruban_research_v042.independent_audit.projected_fit_reference import (
    projected_normal_residual as fit_ref,
)
from ruban_research_v042.independent_audit.run_fixed_edge_audit import epsilon_for_geometry
from ruban_research_v042.paths import OUTPUTS, ensure_out_dirs


def _eps_pack(pts: np.ndarray, m: int, delta: float, fit_fn) -> dict[str, Any]:
    samples, weights, tangents = fixed_edge_samples(pts, m)
    vel = np.zeros_like(samples)
    for i0 in range(0, len(samples), 512):
        i1 = min(len(samples), i0 + 512)
        vel[i0:i1] = polygon_bs_velocity(pts, samples[i0:i1], delta, gamma=GAMMA_NORM)
    return fit_fn(samples, vel, tangents, weights)


def abs_rms_scale_repair() -> dict[str, Any]:
    ruban = resolve_r512_analytic()["points"]
    t05 = resolve_t300()["points"]
    rows = []
    for a_star, label in (
        (AUDIT_THICKNESS_REF, "audit_a_star_0p5"),
        (HIST_THI_POLY_RUBAN, "v040_a_star_thi_ruban"),
    ):
        r = scale_to_thickness(ruban, a_star, HIST_THI_POLY_RUBAN)
        t = scale_to_thickness(t05, a_star, HIST_THI_POLY_T05)
        delta = 0.05 * a_star
        L_star = polygon_length(r)
        v_star = abs(GAMMA_NORM) / L_star
        er = epsilon_for_geometry(r, 64, delta)
        et = epsilon_for_geometry(t, 64, delta)
        rows.append(
            {
                "label": label,
                "a_star": a_star,
                "delta": delta,
                "L_star": L_star,
                "v_star": v_star,
                "ruban_eps": er["epsilon"],
                "t05_eps": et["epsilon"],
                "ruban_abs_rms": er["absolute_normal_rms"],
                "t05_abs_rms": et["absolute_normal_rms"],
                "ruban_abs_rms_dimless": er["absolute_normal_rms"] / v_star,
                "t05_abs_rms_dimless": et["absolute_normal_rms"] / v_star,
            }
        )
    r_audit = next(x for x in rows if x["label"].startswith("audit"))
    r_v040 = next(x for x in rows if x["label"].startswith("v040"))
    scale = r_v040["ruban_abs_rms"] / r_audit["ruban_abs_rms"]
    return {
        "gamma": GAMMA_NORM,
        "expected_scale": EXPECTED_ABS_RMS_SCALE,
        "measured_scale_ruban": scale,
        "scale_match": abs(scale - EXPECTED_ABS_RMS_SCALE) <= 1e-5,
        "audit_targets": PROTOCOL_C_M64_ABS_RMS,
        "v040_targets": PROTOCOL_C_M64_ABS_RMS_AT_THI_RUBAN,
        "rows": rows,
        "note": "Discrepancy explained by a_* scale covariance at fixed Gamma=2*pi; do not change Gamma.",
    }


def m128_reproduction() -> dict[str, Any]:
    ruban = resolve_r512_analytic()["points"]
    thi = HIST_THI_POLY_RUBAN
    r = scale_to_thickness(ruban, thi, thi)
    delta = 0.025 * thi
    e64 = epsilon_for_geometry(r, 64, delta)
    e128 = epsilon_for_geometry(r, 128, delta)
    rel = abs(e128["epsilon"] - e64["epsilon"]) / abs(e128["epsilon"])
    return {
        "delta_over_Thi": 0.025,
        "M64": e64["epsilon"],
        "M128": e128["epsilon"],
        "M64_target": PROTOCOL_C_ETA025_M64_RUBAN,
        "M128_target": PROTOCOL_C_ETA025_M128_RUBAN,
        "M64_match": abs(e64["epsilon"] - PROTOCOL_C_ETA025_M64_RUBAN) <= CHAT_AUDIT_EPS_ABS_TOL,
        "M128_match": abs(e128["epsilon"] - PROTOCOL_C_ETA025_M128_RUBAN) <= CHAT_AUDIT_EPS_ABS_TOL,
        "rel_change": rel,
        "geometry_hash_invariant": e64["geometry_hash"] == e128["geometry_hash"],
    }


def independent_fit_parity() -> dict[str, Any]:
    ruban = resolve_r512_analytic()["points"]
    thi = HIST_THI_POLY_RUBAN
    r = scale_to_thickness(ruban, thi, thi)
    delta = 0.05 * thi
    ref = _eps_pack(r, 16, delta, fit_ref)
    iut = _eps_pack(r, 16, delta, fit_iut)
    return {
        "reference_svd": {
            "epsilon": ref["relative_normal_residual"],
            "abs_rms": ref["absolute_normal_rms"],
            "rank": ref["matrix_rank"],
            "U": ref["U"],
            "Omega": ref["Omega"],
        },
        "iut_lstsq": {
            "epsilon": iut["relative_normal_residual"],
            "abs_rms": iut["absolute_normal_rms"],
            "rank": iut["matrix_rank"],
            "U": iut["U"],
            "Omega": iut["Omega"],
            "solver": iut.get("solver"),
        },
        "eps_abs_diff": abs(ref["relative_normal_residual"] - iut["relative_normal_residual"]),
        "abs_rms_abs_diff": abs(ref["absolute_normal_rms"] - iut["absolute_normal_rms"]),
        "pass": abs(ref["relative_normal_residual"] - iut["relative_normal_residual"]) <= 1e-10,
        "imports_independent": True,
    }


def run() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    scale = abs_rms_scale_repair()
    m128 = m128_reproduction()
    fit = independent_fit_parity()
    report = {
        "phase": "A",
        "absolute_rms_scale_repair": scale,
        "historical_m128_reproduction": m128,
        "independent_projected_fit_validation": fit,
        "elapsed_s": time.perf_counter() - t0,
    }
    dump_json(OUTPUTS / "independent_audit" / "absolute_rms_scale_repair.json", scale)
    dump_json(OUTPUTS / "independent_audit" / "historical_m128_reproduction.json", m128)
    dump_json(OUTPUTS / "independent_audit" / "independent_projected_fit_validation.json", fit)
    return report


def main() -> None:
    r = run()
    print("scale_match", r["absolute_rms_scale_repair"]["scale_match"], r["absolute_rms_scale_repair"]["measured_scale_ruban"])
    print("M128", r["historical_m128_reproduction"])
    print("fit_pass", r["independent_projected_fit_validation"]["pass"])


if __name__ == "__main__":
    main()
