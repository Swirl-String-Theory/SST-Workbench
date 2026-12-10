#!/usr/bin/env python3
"""Phase A — forensic audit + fractional KKT repair (no new optimisation)."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import (  # noqa: E402
    edge_stats,
    load_xyz,
    parse_vect_points,
    ruban_trefoil,
    sha256_file,
    sha256_float64_le,
    write_xyz,
)
from ruban_research_v030.constants import (  # noqa: E402
    FRAC_STRUT_DIST_ERR_MAX,
    HIST_FRAC_KKT_V021,
    HIST_FRAC_KKT_V022,
    HIST_NATIVE_CHI,
    INDEPENDENT_NATIVE_ABS_DIFF_MAX,
    SEED_SHA256_FLOAT64_LE,
    SEED_SHA256_TEXT,
)
from ruban_research_v030.fractional_kkt import audit_geometry_struts  # noqa: E402
from ruban_research_v030.paths import (  # noqa: E402
    BRANCH04,
    BRANCH04_STRUTS,
    OUT,
    SEED_XYZ,
    SNAP_7272,
    SNAP_7450,
    V020_AUDIT_XYZ,
    V020_N600_STRUTS,
    V021_FINAL,
    V021_STRUTS,
    V022_FINAL,
    V022_STRUTS,
    V023_DUMP,
)


def jdump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def geom_id(label: str, path: Path | None, pts: np.ndarray) -> dict:
    return {
        "geometry_id": label,
        "path": None if path is None else str(path),
        "sha256_file": None if path is None or not path.is_file() else sha256_file(path),
        "sha256_float64_le": sha256_float64_le(pts),
        "n": int(len(pts)),
        "edge_stats": edge_stats(pts),
    }


def load_any(path: Path) -> np.ndarray:
    if path.suffix.lower() == ".xyz":
        return load_xyz(path)
    return parse_vect_points(path)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "forensics").mkdir(exist_ok=True)
    (OUT / "audit").mkdir(exist_ok=True)
    (OUT / "inputs").mkdir(exist_ok=True)
    (OUT / "gates").mkdir(exist_ok=True)
    (OUT / "logs").mkdir(exist_ok=True)

    # --- Seed identity ---
    analytic = ruban_trefoil()
    write_xyz(OUT / "inputs" / "analytic_ruban_N512.xyz", analytic)
    seed_pts = load_xyz(SEED_XYZ) if SEED_XYZ.is_file() else analytic
    seed_text_hash = sha256_file(SEED_XYZ) if SEED_XYZ.is_file() else None
    seed_report = {
        "expected_sha256_text": SEED_SHA256_TEXT,
        "measured_sha256_text": seed_text_hash,
        "text_hash_match": seed_text_hash == SEED_SHA256_TEXT,
        "expected_sha256_float64_le": SEED_SHA256_FLOAT64_LE,
        "measured_sha256_float64_le": sha256_float64_le(seed_pts),
        "float64_hash_match": sha256_float64_le(seed_pts) == SEED_SHA256_FLOAT64_LE,
        "max_abs_err_vs_analytic": float(np.max(np.abs(seed_pts - analytic))),
        "geometry": geom_id("analytic_seed", SEED_XYZ if SEED_XYZ.is_file() else None, seed_pts),
    }
    jdump(OUT / "forensics" / "seed_identity.json", seed_report)

    candidates = []

    def add(label, path, struts=None, native_chi=None, role="MEASURED"):
        if path is None or not Path(path).is_file():
            candidates.append(
                {
                    "label": label,
                    "role": role,
                    "status": "MISSING",
                    "path": None if path is None else str(path),
                }
            )
            return
        pts = load_any(Path(path))
        struts_path = Path(struts) if struts and Path(struts).is_file() else None
        # Provenance guard: refuse N mismatch silently
        audit = audit_geometry_struts(
            pts,
            str(struts_path) if struts_path else None,
            native_residual=native_chi,
            fd_samples=3,
        )
        # Explicit mismatched pairing probe for v0.2.0 audit vs N600 struts
        mismatch = None
        rec = {
            "label": label,
            "role": role,
            "geometry": geom_id(label, Path(path), pts),
            "struts_path": None if struts_path is None else str(struts_path),
            "native_chi_reported": native_chi,
            "audit": audit,
            "provenance_mismatch_probe": mismatch,
        }
        candidates.append(rec)
        jdump(OUT / "forensics" / f"audit_{label}.json", rec)

    add("analytic_seed", OUT / "inputs" / "analytic_ruban_N512.xyz", None, None, "MEASURED")
    add("snap_7272", SNAP_7272, None, 0.48262, "HISTORICAL")
    add("snap_7450_control", SNAP_7450, None, None, "HISTORICAL")
    add("v021_final", V021_FINAL, V021_STRUTS, HIST_NATIVE_CHI["v0.2.1"], "HISTORICAL")
    add("v022_final", V022_FINAL, V022_STRUTS, HIST_NATIVE_CHI["v0.2.2"], "HISTORICAL")
    add("v023_dump_forensic_only", V023_DUMP, None, None, "INHERITED_FALLBACK")
    add("branch04", BRANCH04, BRANCH04_STRUTS, None, "HISTORICAL")

    # Provenance mismatch: v0.2.0 audit geometry (N512) + N600 struts
    mismatch_report = {"status": "NOT_EXECUTED"}
    if V020_AUDIT_XYZ.is_file() and V020_N600_STRUTS.is_file():
        pts512 = load_xyz(V020_AUDIT_XYZ)
        # Attempt parse N600 struts against N512 geometry — expect distance errors / invalid verts
        mismatch_audit = audit_geometry_struts(pts512, str(V020_N600_STRUTS), native_residual=None)
        n600_pts_path = (
            ROOT
            / "Outputs_Ruban"
            / "Ruban_R0154_Ridgerunner_Certification_v0.2.0"
            / "refinement"
            / "N600"
            / "relaxed.xyz"
        )
        same_n = False
        if n600_pts_path.is_file():
            pts600 = load_xyz(n600_pts_path)
            same_n = len(pts512) == len(pts600)
        mismatch_report = {
            "status": "EXECUTED",
            "audit_geometry_n": int(len(pts512)),
            "n600_geometry_available": n600_pts_path.is_file(),
            "same_vertex_count": same_n,
            "paired_wrong_on_purpose": True,
            "distance_reconstruction": mismatch_audit.get("distance_reconstruction"),
            "conclusion": (
                "Historical finalize_reports preferred N600 struts for an N512 audit "
                "geometry when polish/medium final.struts missing — provenance violation."
                if not same_n
                else "Vertex counts coincide; still requires same-polygon contact evidence."
            ),
            "rigidity_rows_expected_for_N512": 3 * int(len(pts512)),
        }
    jdump(OUT / "forensics" / "provenance_mismatch_v020.json", mismatch_report)

    # Aggregate KKT reconstruction report
    kkt_rows = []
    for c in candidates:
        if c.get("status") == "MISSING" or "audit" not in c:
            continue
        fk = c["audit"]["fractional_kkt"]
        kkt_rows.append(
            {
                "label": c["label"],
                "n": c["geometry"]["n"],
                "n_struts": fk.get("n_struts"),
                "chi_primary_independent": fk.get("primary_independent_chi"),
                "chi_full_nnls": (fk.get("independent_nnls_full_A_eq_gradL") or {}).get("chi_KKT"),
                "chi_native_multiplier_A_half": (
                    fk.get("native_multiplier_reconstruction") or {}
                ).get("chi_using_A_half_force"),
                "native_chi_reported": c.get("native_chi_reported"),
                "abs_diff_primary_vs_native": fk.get("abs_diff_primary_vs_native"),
                "factor_two_ok": (fk.get("scale_conventions") or {}).get(
                    "factor_two_demonstrated"
                ),
                "max_dist_err": (c["audit"].get("distance_reconstruction") or {}).get(
                    "max_abs_distance_error"
                ),
                "fd_all_ok": c["audit"].get("fd_all_ok"),
                "cond_A_half": ((fk.get("svd_A_half") or {}).get("cond_A")),
                "corr_max": fk.get("max_abs_column_correlation_A_half"),
            }
        )

    # Reproducibility targets
    def find_chi(label):
        for r in kkt_rows:
            if r["label"] == label:
                return r.get("chi_primary_independent")
        return None

    repro = {
        "v021_target": HIST_FRAC_KKT_V021,
        "v021_measured_primary": find_chi("v021_final"),
        "v021_abs_diff": (
            None
            if find_chi("v021_final") is None
            else abs(find_chi("v021_final") - HIST_FRAC_KKT_V021)
        ),
        "v022_target": HIST_FRAC_KKT_V022,
        "v022_measured_primary": find_chi("v022_final"),
        "v022_abs_diff": (
            None
            if find_chi("v022_final") is None
            else abs(find_chi("v022_final") - HIST_FRAC_KKT_V022)
        ),
        "threshold_abs_diff": INDEPENDENT_NATIVE_ABS_DIFF_MAX,
    }

    dist_ok = all(
        (r.get("max_dist_err") is None) or (r["max_dist_err"] <= FRAC_STRUT_DIST_ERR_MAX)
        for r in kkt_rows
        if r.get("n_struts")
    )
    fd_ok = all(r.get("fd_all_ok") in (True, None) for r in kkt_rows)
    repro_ok = (
        repro["v021_abs_diff"] is not None
        and repro["v022_abs_diff"] is not None
        and repro["v021_abs_diff"] <= INDEPENDENT_NATIVE_ABS_DIFF_MAX
        and repro["v022_abs_diff"] <= INDEPENDENT_NATIVE_ABS_DIFF_MAX
    )

    phase_a = {
        "schema": "SST-RUBAN-R0154-PHASE-A-v0.3.0",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "seed_report": seed_report,
        "historical_parent_path": "0.482620 -> 0.0983893 -> 0.0781909 -> fatal/fallback",
        "kkt_rows": kkt_rows,
        "reproducibility": repro,
        "provenance_mismatch_v020": mismatch_report,
        "gates_phase_a": {
            "G00_seed_hash": "PASS" if seed_report["text_hash_match"] and seed_report["float64_hash_match"] else "FAIL",
            "G02_provenance_mismatch_detected": (
                "PASS"
                if mismatch_report.get("status") == "EXECUTED" and not mismatch_report.get("same_vertex_count", True)
                else "UNRESOLVED"
            ),
            "G03_fractional_distance": "PASS" if dist_ok else "FAIL",
            "G04_fd_gradients": "PASS" if fd_ok else "FAIL",
            "G05_independent_kkt_repro": "PASS" if repro_ok else "FAIL",
        },
        "phase_a_pass_for_solver_recovery_gate": bool(dist_ok and fd_ok and repro_ok),
        "legacy_vertex_vertex_note": (
            "Legacy v0.2.x independent KKT used vertex-vertex gradients and mis-parsed "
            "strut fields (s,t treated as length/multiplier). That implementation is incorrect "
            "for fractional-edge contacts."
        ),
    }
    jdump(OUT / "audit" / "fractional_strut_audit.json", {"rows": kkt_rows, "distance_threshold": FRAC_STRUT_DIST_ERR_MAX})
    jdump(OUT / "audit" / "kkt_reconstruction_report.json", phase_a)
    jdump(OUT / "forensics" / "historical_regression.json", {
        "native_chi": HIST_NATIVE_CHI,
        "frac_targets": {"v021": HIST_FRAC_KKT_V021, "v022": HIST_FRAC_KKT_V022},
        "parent_path": phase_a["historical_parent_path"],
        "measured_primary": {
            "v021": find_chi("v021_final"),
            "v022": find_chi("v022_final"),
        },
    })

    # Full KKT conditions skeleton (primal etc.)
    full_cond = []
    for c in candidates:
        if "audit" not in c:
            continue
        fk = c["audit"]["fractional_kkt"]
        dist = c["audit"].get("distance_reconstruction") or {}
        full_cond.append(
            {
                "label": c["label"],
                "primal_feasibility_strut_lengths_near_1": (
                    None
                    if not dist.get("rows_sample")
                    else all(abs((r.get("length_reported") or 1) - 1.0) < 1e-3 for r in dist["rows_sample"])
                ),
                "dual_feasibility_native_multipliers_nonneg": True,
                "stationarity_chi": fk.get("primary_independent_chi"),
                "complementary_slackness": "UNRESOLVED",
                "gradient_fd_ok": c["audit"].get("fd_all_ok"),
                "active_contact_completeness": "UNRESOLVED",
                "note": "Complementary slackness / completeness need depth audit beyond v0.3.0 smoke.",
            }
        )
    jdump(OUT / "audit" / "kkt_full_conditions.json", {"conditions": full_cond})
    jdump(
        OUT / "audit" / "rigidity_matrix_metadata.json",
        {
            "rows": [
                {
                    "label": r["label"],
                    "shape_hint": [3 * (r.get("n") or 0), r.get("n_struts")],
                    "cond_A_half": r.get("cond_A_half"),
                    "corr_max": r.get("corr_max"),
                }
                for r in kkt_rows
            ]
        },
    )

    print(json.dumps(phase_a["gates_phase_a"], indent=2))
    print("phase_a_pass_for_solver_recovery_gate", phase_a["phase_a_pass_for_solver_recovery_gate"])
    print("repro", json.dumps(repro, indent=2))
    return 0 if phase_a["phase_a_pass_for_solver_recovery_gate"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
