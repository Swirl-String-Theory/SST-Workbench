#!/usr/bin/env python3
"""Phase B — per-candidate gates from measurements. No hardcoded PASS."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import (  # noqa: E402
    load_xyz,
    min_nonadjacent_distance_legacy,
    parse_vect_points,
)
from ruban_cert_v020.topology import approximate_writhe  # noqa: E402
from ruban_research_v030.struts import parse_struts_file_fractional  # noqa: E402
from ruban_research_v031.c3_symmetry import c3_residual  # noqa: E402
from ruban_research_v031.complete_kkt import evaluate_complete_kkt  # noqa: E402
from ruban_research_v031.constants import (  # noqa: E402
    A_TARGET,
    CHI_KKT_MAX,
    EDGE_CV_MAX,
    EDGE_RATIO_MAX,
    EPS_ROP_MAX,
    EXEC_EXECUTED,
    EXEC_NOT,
    FRAC_STRUT_DIST_ERR_MAX,
    GATE_BLOCKED,
    GATE_FAIL,
    GATE_MAP_V030_TO_V031,
    GATE_PASS,
    GATE_UNRESOLVED,
    GILBERT_ROP_RAD_3_1,
    HIST_NATIVE_CHI_T05_FULL,
    INDEPENDENT_NATIVE_ABS_DIFF_MAX,
)
from ruban_research_v031.evidence import (  # noqa: E402
    compare_le,
    file_sha,
    independent_thickness,
    jdump,
    jload,
    last_logfile_value,
    make_gate,
    ropelength_block,
    sha256_points,
    strict_thickness_status,
)
from ruban_research_v031.paths import (  # noqa: E402
    BRANCH04,
    BRANCH04_STRUTS,
    OUT,
    SEED_XYZ,
    T05_FULL_STRUTS,
    T05_FULL_VECT,
    T05_PILOT_STRUTS,
    T05_PILOT_VECT,
    T05_SMOKE_STRUTS,
    T05_SMOKE_VECT,
    V022_FINAL,
    V022_STRUTS,
)


def _load_geometry(path: Path) -> np.ndarray:
    if path.suffix.lower() == ".xyz":
        return load_xyz(path)
    return parse_vect_points(path)


def _native_logs(vect: Path) -> dict:
    rr = vect.parent
    logs = rr / "logfiles"
    if not logs.is_dir():
        return {}
    return {
        "residual": last_logfile_value(logs / "residual.dat"),
        "thickness": last_logfile_value(logs / "thickness.dat"),
        "ropelength": last_logfile_value(logs / "ropelength.dat"),
        "rcond": last_logfile_value(logs / "rcond.dat"),
        "length": last_logfile_value(logs / "length.dat"),
        "log_dir": str(logs),
    }


def _specs() -> list[dict]:
    return [
        {"id": "analytic_seed", "vect": SEED_XYZ, "struts": None, "parent": None},
        {"id": "branch04", "vect": BRANCH04, "struts": BRANCH04_STRUTS, "parent": "analytic_seed"},
        {"id": "v022_final", "vect": V022_FINAL, "struts": V022_STRUTS, "parent": "branch04"},
        {"id": "T05_smoke", "vect": T05_SMOKE_VECT, "struts": T05_SMOKE_STRUTS, "parent": "branch04"},
        {"id": "T05_pilot", "vect": T05_PILOT_VECT, "struts": T05_PILOT_STRUTS, "parent": "branch04"},
        {"id": "T05_full", "vect": T05_FULL_VECT, "struts": T05_FULL_STRUTS, "parent": "branch04"},
    ]


def _kkt_for(cid: str, pts: np.ndarray, struts: Path | None, native: float | None) -> dict:
    phase_a = jload(OUT / "audit" / "independent_complete_kkt.json", {})
    cached = phase_a.get(cid) if isinstance(phase_a, dict) else None
    if cached and cached.get("chi_complete") is not None:
        audit = jload(OUT / "audit" / f"complete_kkt_{cid}.json", {})
        native_block = (audit or {}).get("kkt_native_contacts") or {}
        return {
            "origin": "phase_a_recompute",
            "evidence": str(OUT / "audit" / "independent_complete_kkt.json"),
            "chi_complete": cached.get("chi_complete"),
            "chi_strut_only": cached.get("chi_strut_only"),
            "abs_diff_vs_native": cached.get("abs_diff_vs_native"),
            "n_kinks_modelled": cached.get("n_kinks_modelled"),
            "shape": cached.get("shape"),
            "minrad_gradient_all_ok": cached.get("minrad_gradient_all_ok"),
            "native_residual": cached.get("native_residual"),
            "distance_max_abs_err": phase_a.get(f"{cid}_strut_distance_max_abs_err"),
            "dual_feasibility_fitted": native_block.get("dual_feasibility_fitted"),
            "native_multipliers_all_zero": native_block.get("native_multipliers_all_zero"),
            "execution_state": EXEC_EXECUTED,
        }
    data = (
        parse_struts_file_fractional(struts)
        if struts and Path(struts).is_file()
        else {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0, "parse_ok": False}
    )
    print(f"phase B KKT {cid} struts={data.get('n_struts')} kinks={data.get('n_kinks')}", flush=True)
    kkt = evaluate_complete_kkt(pts, data, native_residual=native)
    return {
        "origin": "phase_b_evaluate_complete_kkt",
        "evidence": None,
        "chi_complete": kkt["chi_complete"],
        "chi_strut_only": kkt["chi_strut_only"],
        "abs_diff_vs_native": kkt["abs_diff_complete_vs_native"],
        "n_kinks_modelled": kkt["n_kinks_modelled"],
        "shape": kkt["rigidity_matrix_shape_complete"],
        "dual_feasibility_fitted": kkt["dual_feasibility_fitted"],
        "native_multipliers_all_zero": kkt["native_multipliers_all_zero"],
        "native_residual": native,
        "execution_state": EXEC_EXECUTED,
        "kkt": kkt,
    }


def _measure(spec: dict) -> dict:
    cid = spec["id"]
    vect = Path(spec["vect"]) if spec["vect"] else None
    struts = Path(spec["struts"]) if spec["struts"] else None
    if vect is None or not vect.is_file():
        return {"id": cid, "present": False, "reason": f"missing geometry {vect}"}
    pts = _load_geometry(vect)
    logs = _native_logs(vect) if vect.suffix.lower() == ".vect" else {}
    strut_data = parse_struts_file_fractional(struts) if struts and struts.is_file() else None
    proxy = independent_thickness(pts, strut_data)
    native_thi = logs.get("thickness")
    if native_thi is not None:
        thi = float(native_thi)
        thi_origin = "native_octrope_thickness.dat"
    else:
        thi = proxy["Thi_p_proxy"]
        thi_origin = "polygonal_proxy_no_octrope_log"
    rop = ropelength_block(pts, thi_p=thi, thi_origin=thi_origin)
    print(f"phase B topology {cid}", flush=True)
    writhe = float(approximate_writhe(pts))
    min_sep = float(min_nonadjacent_distance_legacy(pts, exclude=5))
    kkt = _kkt_for(cid, pts, struts, logs.get("residual"))
    c3 = c3_residual(pts, n_starts=8)
    parent_sha = None
    return {
        "id": cid,
        "present": True,
        "parent_id": spec["parent"],
        "parent_geometry_sha256": parent_sha,
        "N": int(len(pts)),
        "geometry_sha256": sha256_points(pts),
        "vect_sha256": file_sha(vect),
        "struts_sha256": file_sha(struts) if struts and struts.is_file() else None,
        "vect": str(vect),
        "struts": str(struts) if struts else None,
        "native_logs": logs,
        "thickness_proxy": proxy,
        "Thi_p_used": thi,
        "Thi_p_origin": thi_origin,
        "strict_thickness": strict_thickness_status(thi),
        "ropelength": rop,
        "writhe": writhe,
        "chirality_proxy": "R" if writhe >= 0 else "L",
        "min_nonadjacent_distance": min_sep,
        "self_intersection_proxy": bool(min_sep < 1e-8),
        "kkt": {k: v for k, v in kkt.items() if k != "kkt"},
        "c3": c3,
        "solver_step": "archived_final" if logs else "static_geometry",
    }


def _gates_for(row: dict) -> list[dict]:
    cid = row["id"]
    if not row.get("present"):
        return [
            make_gate(
                gate_id="G02",
                description="Geometry/contact identity",
                scientific_status=GATE_BLOCKED,
                execution_state=EXEC_NOT,
                candidate_id=cid,
                reason=row.get("reason"),
            )
        ]
    kkt = row["kkt"]
    rop = row["ropelength"]
    chi = kkt.get("chi_complete")
    abs_diff = kkt.get("abs_diff_vs_native")
    eps_rop = rop.get("eps_Rop_using_actual_Thi")
    edge_ratio = rop.get("edge_ratio")
    edge_cv = rop.get("edge_cv")
    executed = kkt.get("execution_state") == EXEC_EXECUTED
    g04 = GATE_UNRESOLVED
    if cid == "T05_full":
        kink_doc = jload(OUT / "audit" / "kink_reconstruction_report.json", {})
        hist_err = kink_doc.get("historical_max_abs_diff")
        g04 = compare_le(hist_err, 1e-3, executed=hist_err is not None)
    elif executed:
        g04 = GATE_UNRESOLVED
    grad_ok = kkt.get("minrad_gradient_all_ok")
    if grad_ok is True:
        g05 = GATE_PASS
    elif grad_ok is False:
        g05 = GATE_FAIL
    else:
        g05 = GATE_UNRESOLVED if executed else GATE_BLOCKED
    numeric_joint = (
        executed
        and chi is not None
        and chi <= CHI_KKT_MAX
        and eps_rop is not None
        and eps_rop <= EPS_ROP_MAX
        and edge_ratio is not None
        and edge_ratio <= EDGE_RATIO_MAX
        and edge_cv is not None
        and edge_cv <= EDGE_CV_MAX
        and row["strict_thickness"] == GATE_PASS
    )
    if not executed:
        g17 = GATE_BLOCKED
    elif numeric_joint:
        g17 = GATE_UNRESOLVED
        g17_reason = "Numeric local gates met; topology remains a proxy, so joint certification is unresolved."
    else:
        g17 = GATE_FAIL
        g17_reason = "At least one local numeric gate fails on this candidate."
    if numeric_joint:
        pass
    else:
        g17_reason = g17_reason if executed else "Complete KKT was not measured."
    c3 = row["c3"]
    if c3.get("execution_state") != EXEC_EXECUTED:
        g18_status = GATE_BLOCKED
        g18_exec = EXEC_NOT
    else:
        g18_exec = EXEC_EXECUTED
        g18_status = GATE_PASS if c3.get("below_exploratory_threshold") else GATE_FAIL
    dist_err = kkt.get("distance_max_abs_err")
    gates = [
        make_gate(
            gate_id="G02",
            description="Geometry/contact identity",
            scientific_status=GATE_PASS,
            execution_state=EXEC_EXECUTED,
            candidate_id=cid,
            measured={"geometry_sha256": row["geometry_sha256"], "struts_sha256": row["struts_sha256"], "N": row["N"]},
            evidence_paths=[row["vect"]],
            measurement_origin="sha256 of the loaded geometry",
        ),
        make_gate(
            gate_id="G03",
            description="Fractional strut distance reconstruction",
            scientific_status=compare_le(dist_err, FRAC_STRUT_DIST_ERR_MAX, executed=dist_err is not None),
            execution_state=EXEC_EXECUTED if dist_err is not None else EXEC_NOT,
            candidate_id=cid,
            metric="max_abs_distance_error",
            threshold=FRAC_STRUT_DIST_ERR_MAX,
            threshold_source="v0.3.0 audit tolerance",
            measured=dist_err,
            measurement_origin=kkt.get("origin"),
        ),
        make_gate(
            gate_id="G04",
            description="MinRad constraint correctness against historical T05 full radii",
            scientific_status=g04 if cid == "T05_full" else GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED if cid == "T05_full" and g04 in (GATE_PASS, GATE_FAIL) else EXEC_NOT,
            candidate_id=cid,
            threshold=1e-3,
            threshold_source="historical audit radii quoted to about 1e-6; comparison tolerance 1e-3",
            measured=None if cid != "T05_full" else jload(OUT / "audit" / "kink_reconstruction_report.json", {}).get("historical_max_abs_diff"),
            reason=None if cid == "T05_full" else "Historical kink-radius table is for T05 full only.",
        ),
        make_gate(
            gate_id="G05",
            description="Analytical versus finite-difference MinRad gradients",
            scientific_status=g05,
            execution_state=EXEC_EXECUTED if grad_ok is not None else EXEC_NOT,
            candidate_id=cid,
            measured=grad_ok,
            threshold_source="FD_GRAD_REL_TOL and FD_GRAD_ABS_TOL",
            evidence_paths=[str(OUT / "audit" / "minrad_gradient_report.json")],
        ),
        make_gate(
            gate_id="G06",
            description="Complete independent stationarity",
            scientific_status=compare_le(chi, CHI_KKT_MAX, executed=executed),
            execution_state=EXEC_EXECUTED if executed else EXEC_NOT,
            candidate_id=cid,
            hypothesis="H-KINK",
            metric="chi_complete",
            definition="min_{lambda>=0} ||grad L - A lambda|| / ||grad L|| with strut and MinRad columns",
            threshold=CHI_KKT_MAX,
            threshold_source="SST Canon v0.8.36",
            measured=chi,
            measurement_origin=kkt.get("origin"),
            evidence_paths=[kkt["evidence"]] if kkt.get("evidence") else [],
            reason="Stationarity only; see G08-G11.",
        ),
        make_gate(
            gate_id="G07",
            description="Native versus independent complete residual",
            scientific_status=compare_le(abs_diff, INDEPENDENT_NATIVE_ABS_DIFF_MAX, executed=abs_diff is not None),
            execution_state=EXEC_EXECUTED if abs_diff is not None else EXEC_NOT,
            candidate_id=cid,
            hypothesis="H-KINK",
            metric="abs(chi_complete - native residual)",
            threshold=INDEPENDENT_NATIVE_ABS_DIFF_MAX,
            threshold_source="v0.3.0 independent/native absolute tolerance",
            measured=abs_diff,
            measurement_origin=kkt.get("origin"),
        ),
        make_gate(
            gate_id="G08",
            description="Strict primal feasibility",
            scientific_status=row["strict_thickness"] if row["Thi_p_used"] is not None else GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED if row["Thi_p_used"] is not None else EXEC_NOT,
            candidate_id=cid,
            metric="Thi_p",
            definition="Thi_p >= a_target with no implicit tolerance",
            threshold=A_TARGET,
            threshold_source="tube radius 0.5; strict inequality direction is Thi_p >= 0.5",
            measured=row["Thi_p_used"],
            measurement_origin=row["Thi_p_origin"],
            reason="A measured thickness below 0.5 is FAIL. The deficit is not rounded away.",
        ),
        make_gate(
            gate_id="G09",
            description="Dual feasibility of the fitted multipliers",
            scientific_status=(
                GATE_PASS
                if kkt.get("dual_feasibility_fitted") is True
                else GATE_FAIL
                if kkt.get("dual_feasibility_fitted") is False
                else GATE_UNRESOLVED
            ),
            execution_state=EXEC_EXECUTED if "dual_feasibility_fitted" in kkt else EXEC_NOT,
            candidate_id=cid,
            measured=kkt.get("dual_feasibility_fitted"),
            reason="NNLS fitted multipliers. Phase A cached rows may omit this flag.",
        ),
        make_gate(
            gate_id="G10",
            description="Complementary slackness",
            scientific_status=GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED if executed else EXEC_NOT,
            candidate_id=cid,
            reason="Inactive-set multipliers were not reconstructed, so complementary slackness stays unresolved.",
        ),
        make_gate(
            gate_id="G11",
            description="Active contact completeness",
            scientific_status=GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED if executed else EXEC_NOT,
            candidate_id=cid,
            measured={"n_kinks_modelled": kkt.get("n_kinks_modelled"), "shape": kkt.get("shape")},
            reason="Kink columns follow the native file or an independent MinRad scan. Struts were not rediscovered by an independent octrope call.",
        ),
        make_gate(
            gate_id="G12",
            description="Actual-thickness ropelength versus Gilbert",
            scientific_status=compare_le(eps_rop, EPS_ROP_MAX, executed=eps_rop is not None),
            execution_state=EXEC_EXECUTED if eps_rop is not None else EXEC_NOT,
            candidate_id=cid,
            metric="eps_Rop",
            definition="|L/Thi_p - 32.743274| / 32.743274",
            threshold=EPS_ROP_MAX,
            threshold_source="SST Canon v0.8.36",
            measured={"eps_Rop": eps_rop, "Rop_rad": rop.get("Rop_rad_L_over_Thi"), "Thi_p": row["Thi_p_used"]},
            measurement_origin=row["Thi_p_origin"],
        ),
        make_gate(
            gate_id="G13",
            description="Strict thickness feasibility",
            scientific_status=row["strict_thickness"],
            execution_state=EXEC_EXECUTED if row["Thi_p_used"] is not None else EXEC_NOT,
            candidate_id=cid,
            threshold=A_TARGET,
            measured=row["Thi_p_used"],
            measurement_origin=row["Thi_p_origin"],
            reason="Documented numerical value is stored even when strict feasibility fails.",
        ),
        make_gate(
            gate_id="G14",
            description="Topology and chirality",
            scientific_status=GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED,
            candidate_id=cid,
            measured={
                "writhe": row["writhe"],
                "chirality_proxy": row["chirality_proxy"],
                "min_nonadjacent_distance": row["min_nonadjacent_distance"],
                "self_intersection_proxy": row["self_intersection_proxy"],
            },
            reason=(
                "Writhe sign and construction are proxies. Continuous isotopy through the "
                "solver is not certified, so this gate is not PASS."
            ),
            measurement_origin="discrete Gauss writhe and non-adjacent separation",
        ),
        make_gate(
            gate_id="G15",
            description="Edge ratio",
            scientific_status=compare_le(edge_ratio, EDGE_RATIO_MAX, executed=True),
            execution_state=EXEC_EXECUTED,
            candidate_id=cid,
            metric="ell_max/ell_min",
            threshold=EDGE_RATIO_MAX,
            threshold_source="SST Canon v0.8.36",
            measured=edge_ratio,
        ),
        make_gate(
            gate_id="G16",
            description="Edge coefficient of variation",
            scientific_status=compare_le(edge_cv, EDGE_CV_MAX, executed=True),
            execution_state=EXEC_EXECUTED,
            candidate_id=cid,
            metric="population CV of edge length",
            threshold=EDGE_CV_MAX,
            threshold_source="SST Canon v0.8.36",
            measured=edge_cv,
        ),
        make_gate(
            gate_id="G17",
            description="Joint local geometry eligibility",
            scientific_status=g17,
            execution_state=EXEC_EXECUTED if executed else EXEC_NOT,
            candidate_id=cid,
            hypothesis="H-EQ",
            measured={
                "chi_complete": chi,
                "eps_Rop": eps_rop,
                "edge_ratio": edge_ratio,
                "edge_cv": edge_cv,
                "strict_thickness": row["strict_thickness"],
            },
            reason=g17_reason,
        ),
        make_gate(
            gate_id="G18",
            description="Exploratory spatial C3 residual",
            scientific_status=g18_status,
            execution_state=g18_exec,
            candidate_id=cid,
            hypothesis="H-C3",
            metric="epsilon_C3",
            threshold=c3.get("threshold"),
            threshold_source=c3.get("threshold_source"),
            measured=c3.get("epsilon_C3"),
            reason=c3.get("reason") or c3.get("note"),
        ),
    ]
    return gates


def _campaign_gates(rows: list[dict]) -> list[dict]:
    missing = [r["id"] for r in rows if not r.get("present")]
    g00 = make_gate(
        gate_id="G00",
        description="Source geometry files present and hashed",
        scientific_status=GATE_FAIL if missing else GATE_PASS,
        execution_state=EXEC_EXECUTED,
        measured={"missing": missing, "n_present": sum(1 for r in rows if r.get("present"))},
        measurement_origin="local v0.2.0 and v0.3.0 output paths",
    )
    full = next((r for r in rows if r["id"] == "T05_full" and r.get("present")), None)
    native = None if full is None else (full.get("native_logs") or {}).get("residual")
    g01 = make_gate(
        gate_id="G01",
        description="T05 full native residual still matches the archived regression target",
        scientific_status=compare_le(
            None if native is None else abs(float(native) - HIST_NATIVE_CHI_T05_FULL),
            5e-8,
            executed=native is not None,
        ),
        execution_state=EXEC_EXECUTED if native is not None else EXEC_NOT,
        candidate_id="T05_full",
        metric="abs(logfile residual - 0.0049902)",
        threshold=5e-8,
        threshold_source="half-ulp of the archived 7-digit residual",
        measured=native,
    )
    blocked = []
    for gid, desc, reason in (
        ("G19", "N600 independent relaxation", "Joint local prerequisites are not treated as passed; ladder not started."),
        ("G20", "N1200 independent relaxation", "Joint local prerequisites are not treated as passed; ladder not started."),
        ("G21", "Resolution convergence", "N600 and N1200 were not executed."),
        ("G22", "Multistart convergence", "Multistart was not repeated in v0.3.1."),
        ("G23", "Contact-map convergence", "No new multistart contact maps were produced."),
        ("G24", "Smooth upper bound", "No validated C1,1 reconstruction with an error bound."),
    ):
        blocked.append(
            make_gate(
                gate_id=gid,
                description=desc,
                scientific_status=GATE_BLOCKED,
                execution_state=EXEC_NOT,
                hypothesis="H-RES" if gid in ("G19", "G20", "G21") else None,
                reason=reason,
            )
        )
    return [g00, g01, *blocked]


def main() -> int:
    measured = []
    all_gates = []
    for spec in _specs():
        row = _measure(spec)
        measured.append(row)
        gates = _gates_for(row)
        all_gates.extend(gates)
        jdump(OUT / "gates" / "by_candidate" / f"{spec['id']}.json", {"candidate": row, "gates": gates})
    all_gates.extend(_campaign_gates(measured))
    # Phase B does not score hydro or GPU gates; those are written by hydro_repair.
    jdump(
        OUT / "gates" / "gate_registry.json",
        {
            "schema": "SST-RUBAN-R0154-GATES-v0.3.1",
            "v030_to_v031_map": GATE_MAP_V030_TO_V031,
            "gates": all_gates,
            "note": "Hydro gates G25-G32 are added by hydro_repair.py. No status here is a hardcoded PASS.",
        },
    )
    jdump(OUT / "certification" / "thickness_report.json", {
        "candidates": [
            {
                "id": r["id"],
                "Thi_p_used": r.get("Thi_p_used"),
                "origin": r.get("Thi_p_origin"),
                "strict_status": r.get("strict_thickness"),
                "proxy": r.get("thickness_proxy"),
                "native_log": (r.get("native_logs") or {}).get("thickness"),
            }
            for r in measured
        ]
    })
    jdump(OUT / "certification" / "ropelength_report.json", {
        "gilbert_reference": GILBERT_ROP_RAD_3_1,
        "candidates": [
            {"id": r["id"], "ropelength": r.get("ropelength"), "strict_thickness": r.get("strict_thickness")}
            for r in measured
        ],
    })
    jdump(OUT / "certification" / "topology_report.json", {
        "strength": "proxy",
        "candidates": [
            {
                "id": r["id"],
                "writhe": r.get("writhe"),
                "chirality_proxy": r.get("chirality_proxy"),
                "min_nonadjacent_distance": r.get("min_nonadjacent_distance"),
                "self_intersection_proxy": r.get("self_intersection_proxy"),
                "full_isotopy_certified": False,
            }
            for r in measured
        ],
    })
    jdump(OUT / "certification" / "symmetry_C3_report.json", {
        "threshold_frozen_before_measurement": True,
        "candidates": [{"id": r["id"], "c3": r.get("c3")} for r in measured],
    })
    for name, reason in (
        ("resolution_convergence.json", "N450-N1200 ladder not started."),
        ("multistart_report.json", "Five-branch multistart not repeated."),
        ("contact_convergence.json", "No new contact-map comparison across a multistart."),
        ("smooth_upper_bound.json", "No validated C1,1 reconstruction."),
    ):
        jdump(
            OUT / "certification" / name,
            {"execution_state": EXEC_NOT, "scientific_status": GATE_BLOCKED, "reason": reason},
        )
    jdump(
        OUT / "certification" / "solver_conditioning_report.json",
        {
            "candidates": [
                {"id": r["id"], "rcond": (r.get("native_logs") or {}).get("rcond"), "native_residual": (r.get("native_logs") or {}).get("residual")}
                for r in measured
            ]
        },
    )
    # Persist measurements without the bulky nested objects duplicated.
    jdump(OUT / "decision" / "candidate_measurements.json", measured)
    print("phase B candidates", [r["id"] for r in measured if r.get("present")], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
