#!/usr/bin/env python3
"""Phase A — complete MinRad/KKT closure deliverables for T05 pilot and full.

Recomputes the independent strut+kink residual. Does not move vertices.
"""

from __future__ import annotations

import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import parse_vect_points  # noqa: E402
from ruban_research_v030.struts import (  # noqa: E402
    parse_struts_file_fractional,
    strut_endpoints,
)
from ruban_research_v031.complete_kkt import (  # noqa: E402
    audit_candidate_complete_kkt,
    evaluate_complete_kkt,
)
from ruban_research_v031.constants import (  # noqa: E402
    A_TARGET,
    CHI_KKT_MAX,
    D_TARGET,
    FRAC_STRUT_DIST_ERR_MAX,
    HIST_EXTERNAL_COMPLETE_T05_FULL,
    HIST_EXTERNAL_COMPLETE_T05_PILOT,
    HIST_NATIVE_CHI_T05_FULL,
    HIST_NATIVE_CHI_T05_PILOT,
    HIST_STRUT_ONLY_T05_FULL,
    HIST_STRUT_ONLY_T05_PILOT,
    HIST_T05_FULL_KINKS,
    INDEPENDENT_NATIVE_ABS_DIFF_MAX,
)
from ruban_research_v031.evidence import file_sha, jdump, sha256_points  # noqa: E402
from ruban_research_v031.minrad import detect_active_minrad, minrad_branches_at  # noqa: E402
from ruban_research_v031.paths import OUT, T05_FULL_STRUTS, T05_FULL_VECT, T05_PILOT_STRUTS, T05_PILOT_VECT  # noqa: E402

CASES = {
    "T05_full": {
        "vect": T05_FULL_VECT,
        "struts": T05_FULL_STRUTS,
        "native_residual": HIST_NATIVE_CHI_T05_FULL,
        "external_complete": HIST_EXTERNAL_COMPLETE_T05_FULL,
        "external_strut_only": HIST_STRUT_ONLY_T05_FULL,
        "historical_kinks": HIST_T05_FULL_KINKS,
    },
    "T05_pilot": {
        "vect": T05_PILOT_VECT,
        "struts": T05_PILOT_STRUTS,
        "native_residual": HIST_NATIVE_CHI_T05_PILOT,
        "external_complete": HIST_EXTERNAL_COMPLETE_T05_PILOT,
        "external_strut_only": HIST_STRUT_ONLY_T05_PILOT,
        "historical_kinks": None,
    },
}


def _conditions(pts: np.ndarray, strut_data: dict, kkt: dict) -> dict:
    strut_viol = []
    for strut in strut_data.get("struts") or []:
        p, q = strut_endpoints(pts, strut)
        gap = D_TARGET - float(np.linalg.norm(p - q))
        if gap > 0.0:
            strut_viol.append(gap)
    kink_viol = []
    for meta in kkt.get("kink_meta") or []:
        r = meta.get("R_branch")
        if r is None:
            continue
        gap = A_TARGET - float(r)
        if gap > 0.0:
            kink_viol.append({"vertex": meta.get("vertex"), "branch": meta.get("branch"), "deficit": gap})
    lambdas = np.asarray(kkt.get("fitted_multipliers_kink") or [], dtype=np.float64)
    head = np.asarray(kkt.get("fitted_multipliers_strut_head") or [], dtype=np.float64)
    dual_sample_min = None
    if head.size or lambdas.size:
        dual_sample_min = float(np.min(np.concatenate([head, lambdas]))) if head.size or lambdas.size else None
    native_mult_zero = bool(kkt.get("native_multipliers_all_zero"))
    return {
        "stationarity": {
            "chi_complete": kkt.get("chi_complete"),
            "chi_strut_only": kkt.get("chi_strut_only"),
            "threshold": CHI_KKT_MAX,
            "stationarity_within_canon": (
                kkt.get("chi_complete") is not None and float(kkt["chi_complete"]) <= CHI_KKT_MAX
            ),
            "note": "Stationarity within 0.005 is not a complete KKT certificate.",
        },
        "primal_feasibility": {
            "strict_rule": "every reconstructed strut length >= 1 and every modelled MinRad branch >= 0.5",
            "n_strut_violations": len(strut_viol),
            "max_strut_deficit": max(strut_viol) if strut_viol else 0.0,
            "kink_deficits": kink_viol,
            "max_kink_deficit": max((row["deficit"] for row in kink_viol), default=0.0),
            "strict_pass": (len(strut_viol) == 0 and len(kink_viol) == 0),
            "no_implicit_tolerance": True,
        },
        "dual_feasibility": {
            "fitted_multipliers_nonnegative": kkt.get("dual_feasibility_fitted"),
            "sample_min_fitted_multiplier": dual_sample_min,
            "note": "NNLS enforces lambda>=0 on the modelled columns. This is the fitted dual, not a native multiplier reconstruction.",
        },
        "complementary_slackness": {
            "status": "UNRESOLVED",
            "reason": (
                "The modelled set is the native active file. Inactive contacts are not "
                "assigned multipliers, so complementary slackness of the full constraint "
                "set is not closed."
            ),
        },
        "native_multipliers_all_zero": native_mult_zero,
        "native_reconstruction_note": kkt.get("native_reconstruction_note"),
    }


def _sensitivity(pts: np.ndarray, strut_data: dict, chi0: float, native: float) -> dict:
    rows = []
    for eps in (1e-6, 1e-4, 1e-3):
        alt = evaluate_complete_kkt(
            pts,
            strut_data,
            native_residual=native,
            use_independent_contacts=True,
            independent_eps=eps,
        )
        rows.append(
            {
                "contact_activation_eps": eps,
                "n_kinks": alt["n_kinks_modelled"],
                "chi_complete": alt["chi_complete"],
                "delta_chi": abs(float(alt["chi_complete"]) - chi0),
            }
        )
    rng = np.random.default_rng(154)
    scale = float(np.sqrt(np.mean(pts * pts)))
    noisy = pts + rng.normal(scale=1e-12 * scale, size=pts.shape)
    noisy_kkt = evaluate_complete_kkt(noisy, strut_data, native_residual=native)
    dchi = abs(float(noisy_kkt["chi_complete"]) - chi0)
    margin = CHI_KKT_MAX - chi0
    export_half_ulp = 5e-8  # native residual exported near 1e-7 absolute
    return {
        "chi0": chi0,
        "margin_to_0_005": margin,
        "contact_activation": rows,
        "float64_abs_perturbation_1e_minus_12_rel": {
            "chi_complete": noisy_kkt["chi_complete"],
            "delta_chi": dchi,
        },
        "native_export_half_ulp_assumed": export_half_ulp,
        "uncertainty_overlaps_canon_boundary": bool(
            dchi >= abs(margin) or export_half_ulp >= abs(margin)
        ),
        "nnls_note": (
            "Primary solve is scipy.optimize.nnls. A separate nonnegativity-clipped "
            "least-squares residual is not treated as the primary chi."
        ),
    }


def _one(cid: str, cfg: dict) -> dict:
    pts = parse_vect_points(cfg["vect"])
    audit = audit_candidate_complete_kkt(
        pts,
        cfg["struts"],
        native_residual=cfg["native_residual"],
        candidate_id=cid,
    )
    data = parse_struts_file_fractional(cfg["struts"])
    primary = audit["kkt_native_contacts"]
    detected = detect_active_minrad(pts, a_target=A_TARGET, eps_active=1e-4)
    native_vertices = sorted(int(k["vertex"]) for k in data.get("kinks") or [])
    detected_vertices = sorted(int(d["vertex"]) for d in detected)
    hist_rows = []
    if cfg["historical_kinks"]:
        for vertex, (r_m_hist, r_p_hist) in cfg["historical_kinks"].items():
            info = minrad_branches_at(pts, vertex)
            hist_rows.append(
                {
                    "vertex": vertex,
                    "historical_R_minus": r_m_hist,
                    "historical_R_plus": r_p_hist,
                    "computed_R_minus": info["R_minus"],
                    "computed_R_plus": info["R_plus"],
                    "abs_diff_minus": abs(float(info["R_minus"]) - r_m_hist),
                    "abs_diff_plus": abs(float(info["R_plus"]) - r_p_hist),
                }
            )
    sens = _sensitivity(pts, data, float(primary["chi_complete"]), cfg["native_residual"])
    return {
        "candidate_id": cid,
        "N": len(pts),
        "geometry_sha256": sha256_points(pts),
        "vect_sha256": file_sha(cfg["vect"]),
        "struts_sha256": file_sha(cfg["struts"]),
        "vect": str(cfg["vect"]),
        "struts": str(cfg["struts"]),
        "audit": audit,
        "conditions": _conditions(pts, data, primary),
        "sensitivity": sens,
        "contact_completeness": {
            "native_kink_vertices": native_vertices,
            "independent_kink_vertices": detected_vertices,
            "kink_vertex_sets_equal": native_vertices == detected_vertices,
            "n_native_kinks": len(native_vertices),
            "n_independent_kinks": len(detected_vertices),
            "strut_completeness": "UNRESOLVED",
            "strut_completeness_reason": (
                "Struts are taken from the native file. An independent octrope "
                "rediscovery was not executed."
            ),
            "native_multipliers_all_zero": primary["native_multipliers_all_zero"],
        },
        "historical_kink_comparison": hist_rows,
        "distance_max_abs_err": (audit.get("distance_reconstruction") or {}).get(
            "max_abs_distance_error"
        ),
    }


def main() -> int:
    audit_dir = OUT / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    done = {}
    for cid, cfg in CASES.items():
        if not cfg["vect"].is_file() or not cfg["struts"].is_file():
            raise FileNotFoundError(f"missing T05 geometry for {cid}")
        print(f"phase A {cid}", flush=True)
        done[cid] = _one(cid, cfg)
        # Drop the bulky nested audit from the summary file; keep the full audit separate.
        jdump(audit_dir / f"complete_kkt_{cid}.json", done[cid]["audit"])

    full = done["T05_full"]
    pilot = done["T05_pilot"]

    def slim_kkt(row: dict) -> dict:
        prim = row["audit"]["primary"]
        return {
            "candidate_id": row["candidate_id"],
            "N": row["N"],
            "geometry_sha256": row["geometry_sha256"],
            "vect_sha256": row["vect_sha256"],
            "struts_sha256": row["struts_sha256"],
            "chi_strut_only": prim["chi_strut_only"],
            "chi_complete": prim["chi_complete"],
            "native_residual": row["audit"]["kkt_native_contacts"]["native_residual_reported"],
            "abs_diff_vs_native": prim["abs_diff_vs_native"],
            "shape": prim["shape"],
            "n_kinks_modelled": prim["n_kinks_modelled"],
            "minrad_gradient_all_ok": row["audit"]["minrad_gradient_all_ok"],
            "reproduces_native": (
                prim["abs_diff_vs_native"] is not None
                and prim["abs_diff_vs_native"] <= INDEPENDENT_NATIVE_ABS_DIFF_MAX
            ),
        }

    jdump(
        audit_dir / "minrad_gradient_report.json",
        {
            "T05_full": full["audit"]["minrad_gradient_fd"],
            "T05_pilot": pilot["audit"]["minrad_gradient_fd"],
            "all_ok": {
                "T05_full": full["audit"]["minrad_gradient_all_ok"],
                "T05_pilot": pilot["audit"]["minrad_gradient_all_ok"],
            },
        },
    )
    jdump(
        audit_dir / "kink_reconstruction_report.json",
        {
            "T05_full_locations": full["audit"]["kink_locations"],
            "T05_pilot_locations": pilot["audit"]["kink_locations"],
            "historical_comparison_T05_full": full["historical_kink_comparison"],
            "historical_max_abs_diff": max(
                (
                    max(row["abs_diff_minus"], row["abs_diff_plus"])
                    for row in full["historical_kink_comparison"]
                ),
                default=None,
            ),
            "note": "Historical radii are regression targets. Computed radii are measurements.",
        },
    )
    jdump(
        audit_dir / "independent_complete_kkt.json",
        {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "convention": "full strut columns + analytical active MinRad branch, scipy NNLS",
            "tolerance_abs_diff": INDEPENDENT_NATIVE_ABS_DIFF_MAX,
            "strut_distance_tolerance": FRAC_STRUT_DIST_ERR_MAX,
            "T05_full": slim_kkt(full),
            "T05_pilot": slim_kkt(pilot),
            "T05_full_strut_distance_max_abs_err": full["distance_max_abs_err"],
            "T05_pilot_strut_distance_max_abs_err": pilot["distance_max_abs_err"],
        },
    )
    jdump(
        audit_dir / "active_contact_completeness.json",
        {"T05_full": full["contact_completeness"], "T05_pilot": pilot["contact_completeness"]},
    )
    jdump(
        audit_dir / "kkt_full_conditions.json",
        {
            "T05_full": full["conditions"],
            "T05_pilot": pilot["conditions"],
            "sensitivity_T05_full": full["sensitivity"],
            "sensitivity_T05_pilot": pilot["sensitivity"],
        },
    )
    jdump(
        audit_dir / "historical_audit_correction.json",
        {
            "error_in_v030_summary": (
                "v0.3.0 paired the best native residual (T05 full) with the best "
                "strut-only independent residual (T05 pilot). Those are different geometries."
            ),
            "same_geometry": {
                "T05_full": slim_kkt(full),
                "T05_pilot": slim_kkt(pilot),
            },
            "external_targets_not_copied_as_measurements": {
                "T05_full_external_complete": HIST_EXTERNAL_COMPLETE_T05_FULL,
                "T05_pilot_external_complete": HIST_EXTERNAL_COMPLETE_T05_PILOT,
            },
        },
    )
    jdump(
        audit_dir / "candidate_identity_audit.json",
        {
            cid: {
                "geometry_sha256": done[cid]["geometry_sha256"],
                "vect_sha256": done[cid]["vect_sha256"],
                "struts_sha256": done[cid]["struts_sha256"],
                "vect": done[cid]["vect"],
                "struts": done[cid]["struts"],
                "N": done[cid]["N"],
            }
            for cid in done
        },
    )
    summary = {cid: slim_kkt(done[cid]) for cid in done}
    jdump(audit_dir / "phase_a_summary.json", summary)
    for cid, row in summary.items():
        ok = row["reproduces_native"]
        print(
            f"{cid} chi_complete={row['chi_complete']} "
            f"abs_diff={row['abs_diff_vs_native']} "
            f"{'REPRODUCED' if ok else 'NOT_REPRODUCED'}",
            flush=True,
        )
    robust = full["sensitivity"]["uncertainty_overlaps_canon_boundary"]
    if robust:
        print("robust certification UNRESOLVED: uncertainty overlaps 0.005", flush=True)
    return 0 if all(row["reproduces_native"] for row in summary.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
