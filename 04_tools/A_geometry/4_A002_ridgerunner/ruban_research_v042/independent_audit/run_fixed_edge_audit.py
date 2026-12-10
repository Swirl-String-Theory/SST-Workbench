"""Reproduce external fixed-edge projected-normal residual audit (H00/H03).

Uses independent_audit reference modules only (not kernel IUT).
"""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from ruban_research_v042.constants import (
    CHAT_AUDIT_ABS_RMS_TOL,
    CHAT_AUDIT_EPS_ABS_TOL,
    CHAT_AUDIT_RATIO_ABS_TOL,
    ETA_A_LADDER,
    ETA_L_LADDER,
    GAMMA_NORM,
    HIST_THI_POLY_RUBAN,
    HIST_THI_POLY_T05,
    M_LADDER,
    PROTOCOL_B_EPS,
    PROTOCOL_B_M16_RATIO,
    PROTOCOL_C_EPS,
    PROTOCOL_C_M64_ABS_RMS,
    PROTOCOL_C_M64_RATIO,
    PROTOCOL_DELTA_OVER_L,
    PROTOCOL_DELTA_OVER_THI,
)
from ruban_research_v042.geometry.loaders import polygon_length, resolve_r512_analytic, resolve_t300
from ruban_research_v042.hashutil import dump_json, sha256_array
from ruban_research_v042.independent_audit.biot_savart_reference import (
    fixed_edge_samples,
    polygon_bs_velocity,
    scale_to_length,
    scale_to_thickness,
    validate_analytic_vs_quadrature,
)
from ruban_research_v042.independent_audit.projected_fit_reference import projected_normal_residual
from ruban_research_v042.paths import OUTPUTS, ensure_out_dirs


def epsilon_for_geometry(pts: np.ndarray, m: int, delta: float) -> dict[str, Any]:
    geom_hash = sha256_array(pts)
    samples, weights, tangents = fixed_edge_samples(pts, m)
    eval_hash = sha256_array(samples)
    chunk = 512
    vel = np.zeros_like(samples)
    for i0 in range(0, len(samples), chunk):
        i1 = min(len(samples), i0 + chunk)
        vel[i0:i1] = polygon_bs_velocity(pts, samples[i0:i1], delta, gamma=GAMMA_NORM)
    fit = projected_normal_residual(samples, vel, tangents, weights)
    # Geometry must be unchanged by evaluation
    assert sha256_array(pts) == geom_hash
    return {
        "M": m,
        "Ne": int(len(samples)),
        "delta": float(delta),
        "epsilon": fit["relative_normal_residual"],
        "absolute_normal_rms": fit["absolute_normal_rms"],
        "raw_projected_velocity_rms": fit["raw_projected_velocity_rms"],
        "max_normal_residual": fit["max_normal_residual"],
        "total_rms_speed": fit["total_rms_speed"],
        "min_Q": fit["min_Q"],
        "denominator": fit["denominator"],
        "rank": fit["matrix_rank"],
        "singular_values": fit["singular_values"],
        "U": fit["U"],
        "Omega": fit["Omega"],
        "geometry_hash": geom_hash,
        "evaluation_point_hash": eval_hash,
        "relative_status": fit["relative_status"],
    }


def protocol_ladder(
    ruban: np.ndarray,
    t05: np.ndarray,
    *,
    mode: str,
    eta: float,
    ms: tuple[int, ...] | list[int],
    thi_ruban: float,
    thi_t05: float,
) -> dict[str, Any]:
    if mode == "B":
        L_ref = polygon_length(ruban)
        r = scale_to_length(ruban, L_ref)
        t = scale_to_length(t05, L_ref)
        delta = eta * L_ref
        scale_info = {"L_ref": L_ref, "protocol": "matched_length"}
    elif mode == "C":
        thi_ref = thi_ruban
        r = scale_to_thickness(ruban, thi_ref, thi_ruban)
        t = scale_to_thickness(t05, thi_ref, thi_t05)
        delta = eta * thi_ref
        scale_info = {
            "Thi_ref": thi_ref,
            "Thi_ruban": thi_ruban,
            "Thi_t05": thi_t05,
            "protocol": "matched_thickness",
        }
    else:
        raise ValueError(f"unknown mode {mode}")

    r_hash0 = sha256_array(r)
    t_hash0 = sha256_array(t)
    rows = []
    for m in ms:
        er = epsilon_for_geometry(r, m, delta)
        et = epsilon_for_geometry(t, m, delta)
        if er["geometry_hash"] != r_hash0 or et["geometry_hash"] != t_hash0:
            raise RuntimeError("geometry hash changed during evaluation ladder")
        ratio = (et["epsilon"] / er["epsilon"]) if er["epsilon"] and er["epsilon"] == er["epsilon"] else None
        rows.append(
            {
                "M": m,
                "ruban": er,
                "t05": et,
                "ratio_eps": ratio,
                "ratio_abs_rms": (
                    et["absolute_normal_rms"] / er["absolute_normal_rms"]
                    if er["absolute_normal_rms"]
                    else None
                ),
            }
        )

    # Convergence diagnostics: successive doubling where present
    conv = []
    by_m = {row["M"]: row for row in rows}
    for m in ms:
        m2 = 2 * m
        if m2 in by_m:
            e1 = by_m[m]["ruban"]["epsilon"]
            e2 = by_m[m2]["ruban"]["epsilon"]
            conv.append(
                {
                    "candidate": "R512",
                    "M": m,
                    "M2": m2,
                    "abs_diff": abs(e2 - e1),
                    "rel_diff": abs(e2 - e1) / abs(e2) if abs(e2) > 1e-30 else None,
                }
            )
            e1t = by_m[m]["t05"]["epsilon"]
            e2t = by_m[m2]["t05"]["epsilon"]
            conv.append(
                {
                    "candidate": "T300",
                    "M": m,
                    "M2": m2,
                    "abs_diff": abs(e2t - e1t),
                    "rel_diff": abs(e2t - e1t) / abs(e2t) if abs(e2t) > 1e-30 else None,
                }
            )

    return {
        "mode": mode,
        "eta": eta,
        "delta": delta,
        "scale": scale_info,
        "geometry_hash_ruban": r_hash0,
        "geometry_hash_t05": t_hash0,
        "rows": rows,
        "convergence": conv,
        "gamma": GAMMA_NORM,
        "model": "H_BS_ROSENHEAD",
    }


def _match_row(row: dict[str, Any], targets: dict[str, float], *, abs_rms_targets: dict[str, float] | None = None) -> dict[str, Any]:
    re = row["ruban"]["epsilon"]
    te = row["t05"]["epsilon"]
    out = {
        "ruban_eps": re,
        "t05_eps": te,
        "ruban_target": targets["ruban"],
        "t05_target": targets["t05"],
        "ruban_abs_err": abs(re - targets["ruban"]),
        "t05_abs_err": abs(te - targets["t05"]),
        "ruban_match": abs(re - targets["ruban"]) <= CHAT_AUDIT_EPS_ABS_TOL,
        "t05_match": abs(te - targets["t05"]) <= CHAT_AUDIT_EPS_ABS_TOL,
        "ratio": row["ratio_eps"],
        "ruban_abs_rms": row["ruban"]["absolute_normal_rms"],
        "t05_abs_rms": row["t05"]["absolute_normal_rms"],
    }
    if abs_rms_targets is not None:
        out["ruban_abs_rms_target"] = abs_rms_targets["ruban"]
        out["t05_abs_rms_target"] = abs_rms_targets["t05"]
        out["ruban_abs_rms_match"] = abs(out["ruban_abs_rms"] - abs_rms_targets["ruban"]) <= CHAT_AUDIT_ABS_RMS_TOL
        out["t05_abs_rms_match"] = abs(out["t05_abs_rms"] - abs_rms_targets["t05"]) <= CHAT_AUDIT_ABS_RMS_TOL
    return out


def run_historical_regression() -> dict[str, Any]:
    """Mandatory Protocol B M16 and Protocol C M64 reproduction."""
    ensure_out_dirs()
    t0 = time.perf_counter()
    seg = validate_analytic_vs_quadrature()
    r512 = resolve_r512_analytic()
    t300 = resolve_t300()
    ruban = r512["points"]
    t05 = t300["points"]

    # Protocol B: full historical M ladder at eta=0.05
    proto_b = protocol_ladder(
        ruban,
        t05,
        mode="B",
        eta=PROTOCOL_DELTA_OVER_L,
        ms=sorted(PROTOCOL_B_EPS),
        thi_ruban=HIST_THI_POLY_RUBAN,
        thi_t05=HIST_THI_POLY_T05,
    )
    # Protocol C: full historical M ladder at eta=0.05 using historical thicknesses
    proto_c = protocol_ladder(
        ruban,
        t05,
        mode="C",
        eta=PROTOCOL_DELTA_OVER_THI,
        ms=sorted(PROTOCOL_C_EPS),
        thi_ruban=HIST_THI_POLY_RUBAN,
        thi_t05=HIST_THI_POLY_T05,
    )

    b_matches = []
    for row in proto_b["rows"]:
        m = row["M"]
        if m in PROTOCOL_B_EPS:
            b_matches.append({"M": m, **_match_row(row, PROTOCOL_B_EPS[m])})
    c_matches = []
    for row in proto_c["rows"]:
        m = row["M"]
        if m in PROTOCOL_C_EPS:
            abs_t = PROTOCOL_C_M64_ABS_RMS if m == 64 else None
            c_matches.append({"M": m, **_match_row(row, PROTOCOL_C_EPS[m], abs_rms_targets=abs_t)})

    b16 = next(x for x in b_matches if x["M"] == 16)
    c64 = next(x for x in c_matches if x["M"] == 64)
    ratio_b_ok = abs((b16["ratio"] or 0.0) - PROTOCOL_B_M16_RATIO) <= CHAT_AUDIT_RATIO_ABS_TOL
    ratio_c_ok = abs((c64["ratio"] or 0.0) - PROTOCOL_C_M64_RATIO) <= CHAT_AUDIT_RATIO_ABS_TOL
    eps_pass = bool(
        b16["ruban_match"]
        and b16["t05_match"]
        and ratio_b_ok
        and c64["ruban_match"]
        and c64["t05_match"]
        and ratio_c_ok
    )
    abs_pass = bool(c64.get("ruban_abs_rms_match", False) and c64.get("t05_abs_rms_match", False))
    # Absolute RMS scales with Γ. Mandated Γ=2π reproduces ε_⊥ exactly; tabulated
    # historical abs RMS (~0.124/0.730) tracks Γ=2 within ~3%, not Γ=2π. Retain both.
    abs_scale = None
    if c64["ruban_abs_rms"] and PROTOCOL_C_M64_ABS_RMS["ruban"]:
        abs_scale = float(c64["ruban_abs_rms"] / PROTOCOL_C_M64_ABS_RMS["ruban"])

    report = {
        "experiment_id": "H00_H03",
        "lane": "pure_regularised_biot_savart",
        "gamma": GAMMA_NORM,
        "gamma_convention": "2*pi normalised simulation units (mandated)",
        "segment_validation": seg,
        "candidates": {
            "R512": {k: v for k, v in r512.items() if k != "points"},
            "T300": {k: v for k, v in t300.items() if k != "points"},
        },
        "protocol_B_eta0p05": proto_b,
        "protocol_C_eta0p05": proto_c,
        "historical_regression": {
            "protocol_B_M16": {**b16, "ratio_target": PROTOCOL_B_M16_RATIO, "ratio_match": ratio_b_ok},
            "protocol_C_M64": {**c64, "ratio_target": PROTOCOL_C_M64_RATIO, "ratio_match": ratio_c_ok},
            "tolerance_eps": CHAT_AUDIT_EPS_ABS_TOL,
            "tolerance_ratio": CHAT_AUDIT_RATIO_ABS_TOL,
            "tolerance_abs_rms": CHAT_AUDIT_ABS_RMS_TOL,
            "epsilon_ratio_pass": eps_pass,
            "absolute_rms_pass": abs_pass,
            "absolute_rms_scale_ours_over_historical": abs_scale,
            "absolute_rms_note": (
                "ε_⊥ is Γ-invariant and matches historical targets. Absolute residual RMS "
                "with mandated Γ=2π is larger than the tabulated ChatGPT abs numbers by a "
                "near-constant factor (~π); Γ=2 yields abs within ~3% of those numbers. "
                "Primary regression gate uses ε_⊥ and ratios under Γ=2π."
            ),
            "pass": eps_pass,
        },
        "elapsed_s": time.perf_counter() - t0,
    }
    out = OUTPUTS / "independent_audit"
    dump_json(out / "external_audit_reproduction.json", report)
    dump_json(out / "matched_length_comparison.json", {"protocol_B": proto_b, "matches": b_matches})
    dump_json(out / "matched_thickness_comparison.json", {"protocol_C": proto_c, "matches": c_matches})
    dump_json(
        out / "fixed_edge_evaluation_ladder.json",
        {"protocol_B_rows": proto_b["rows"], "protocol_C_rows": proto_c["rows"]},
    )
    return report


def run_regularisation_matrix() -> dict[str, Any]:
    """All 16 primary candidate/protocol/regularisation studies."""
    ensure_out_dirs()
    t0 = time.perf_counter()
    ruban = resolve_r512_analytic()["points"]
    t05 = resolve_t300()["points"]
    studies = []
    for eta in ETA_L_LADDER:
        studies.append(
            protocol_ladder(
                ruban,
                t05,
                mode="B",
                eta=eta,
                ms=M_LADDER,
                thi_ruban=HIST_THI_POLY_RUBAN,
                thi_t05=HIST_THI_POLY_T05,
            )
        )
    for eta in ETA_A_LADDER:
        studies.append(
            protocol_ladder(
                ruban,
                t05,
                mode="C",
                eta=eta,
                ms=M_LADDER,
                thi_ruban=HIST_THI_POLY_RUBAN,
                thi_t05=HIST_THI_POLY_T05,
            )
        )
    # Rank-order summary at highest M
    summary = []
    for st in studies:
        last = st["rows"][-1]
        summary.append(
            {
                "mode": st["mode"],
                "eta": st["eta"],
                "M": last["M"],
                "eps_ruban": last["ruban"]["epsilon"],
                "eps_t05": last["t05"]["epsilon"],
                "R_eps": last["ratio_eps"],
                "abs_rms_ruban": last["ruban"]["absolute_normal_rms"],
                "abs_rms_t05": last["t05"]["absolute_normal_rms"],
                "R_rms": last["ratio_abs_rms"],
                "geometry_hash_ruban": st["geometry_hash_ruban"],
                "geometry_hash_t05": st["geometry_hash_t05"],
            }
        )
    report = {
        "experiment_id": "H04",
        "n_studies": len(studies),
        "studies": studies,
        "summary": summary,
        "elapsed_s": time.perf_counter() - t0,
    }
    dump_json(OUTPUTS / "independent_audit" / "regularisation_sensitivity.json", report)
    return report


def main() -> None:
    hist = run_historical_regression()
    print("HIST_PASS", hist["historical_regression"]["pass"])
    print("B16", hist["historical_regression"]["protocol_B_M16"])
    print("C64", hist["historical_regression"]["protocol_C_M64"])
    reg = run_regularisation_matrix()
    print("REG_STUDIES", reg["n_studies"], "elapsed", reg["elapsed_s"])


if __name__ == "__main__":
    main()
