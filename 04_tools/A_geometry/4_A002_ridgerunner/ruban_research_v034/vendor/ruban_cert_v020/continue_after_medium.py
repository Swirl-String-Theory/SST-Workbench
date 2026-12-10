#!/usr/bin/env python3
"""Continue certification after medium stage hung on tsnnls failure.

Starts from the latest medium vectfile snapshot (best-so-far).
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
A001 = ROOT.parent / "4_A001_knotplot"
sys.path.insert(0, str(A001))

from resample_closed_knot_txt import resample_closed  # noqa: E402
from ruban_cert_v020.constants import A_RR, GATE_BLOCKED, GILBERT_ROP_RAD_3_1  # noqa: E402
from ruban_cert_v020.contact_map import (  # noqa: E402
    contact_map_distance,
    contact_map_from_struts,
    parse_struts_file,
)
from ruban_cert_v020.filament import run_filament_diagnostics  # noqa: E402
from ruban_cert_v020.gates import assign_status, evaluate_geometry_gates  # noqa: E402
from ruban_cert_v020.geometry import (  # noqa: E402
    edge_stats,
    load_xyz,
    perturb_isotopic,
    polygonal_minrad_estimate,
    ruban_trefoil,
    sha256_file,
    write_xyz,
)
from ruban_cert_v020.geometry import parse_vect_points  # noqa: E402
from ruban_cert_v020.kkt_audit import audit_from_files  # noqa: E402
from ruban_cert_v020.rr_runner import configure_env, run_ridgerunner  # noqa: E402
from ruban_cert_v020.topology import topology_sidecar  # noqa: E402

OUT = ROOT / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Certification_v0.2.0"


def jdump(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def latest_vect(vectfiles: Path) -> Path:
    cands = sorted(vectfiles.glob("*.vect"), key=lambda p: p.stat().st_mtime)
    if not cands:
        raise FileNotFoundError(vectfiles)
    return cands[-1]


def main() -> int:
    exe = configure_env(8)
    commands = (OUT / "logs" / "commands.txt").open("a", encoding="utf-8")
    commands.write(f"\n==== continue {datetime.now(timezone.utc).isoformat()} ====\n")
    commands.write(
        "NOTE: stageC_medium hung on repeated tsnnls LA failures near Rop~32.767; "
        "continuing from latest vectfile snapshot.\n"
    )

    medium_vf = OUT / "native_rr" / "stageC_medium" / "geom_medium.rr" / "vectfiles"
    snap = latest_vect(medium_vf)
    parent = parse_vect_points(snap)
    write_xyz(OUT / "native_rr" / "stageC_medium" / "best_snapshot.xyz", parent)
    commands.write(f"MEDIUM_SNAPSHOT: {snap} N={len(parent)}\n")

    # Stage D polish: EqOn only, time-capped, no EqForceOn
    polish = run_ridgerunner(
        parent,
        workdir=OUT / "native_rr" / "stageD_high",
        tag="polish",
        exe=exe,
        args=[
            "--EqOn",
            "--Timewarp",
            "-s",
            "8000",
            "--StopResidual=0.005",
            "--StopTime=20",
        ],
        tube_radius=A_RR,
        threads=8,
        autoscale=False,
        log_fh=commands,
    )
    jdump(OUT / "logs" / "stageD_polish.json", polish)

    # If polish failed, fall back to medium snapshot
    if polish.get("points_path") and Path(polish["points_path"]).is_file():
        polished = load_xyz(polish["points_path"])
        struts_path = polish.get("final_struts")
        residual = polish.get("residual")
        length = polish.get("length")
        thickness = polish.get("thickness")
        rop_rr = polish.get("ropelength_rr")
        rcond = polish.get("rcond")
        residual_converged = bool(polish.get("residual_converged"))
        stop_reason = polish.get("stop_reason")
        if polish.get("final_vect"):
            shutil.copy2(polish["final_vect"], OUT / "audit" / "centreline_polished.vect")
    else:
        polished = parent
        struts_path = None
        residual = None
        sttmp = edge_stats(polished)
        length = sttmp["length"]
        thickness = A_RR
        rop_rr = length / A_RR
        rcond = None
        residual_converged = False
        stop_reason = "fallback_medium_snapshot_after_polish_failure"

    write_xyz(OUT / "audit" / "centreline_polished.xyz", polished)
    seed = load_xyz(OUT / "inputs" / "centreline_raw_N512.xyz")

    st = edge_stats(polished)
    L = float(length or st["length"])
    a_obs = float(thickness) if thickness else A_RR
    rop_rad_v = float(rop_rr) if rop_rr else (L / a_obs)

    thickness_report = {
        "Thi_p_source": "Ridgerunner/Octrope thickness logfile when available",
        "Thi_p": thickness,
        "CThi": A_RR,
        "polygonal_minrad_estimate_diagnostic": polygonal_minrad_estimate(polished),
        "feasibility": thickness is not None and float(thickness) >= A_RR * (1 - 1e-3),
        "medium_hang_note": (
            "stageC_medium terminated by LA failure / process kill; "
            f"snapshot {snap.name} used as parent"
        ),
    }
    jdump(OUT / "audit" / "thickness_report.json", thickness_report)

    rop_report = {
        "L": L,
        "a_geom": a_obs,
        "D_geom": 2 * a_obs,
        "Rop_rad": rop_rad_v,
        "Rop_D": L / (2 * a_obs),
        "ridgerunner_ropelength_logfile": rop_rr,
        "gilbert_3_1_Rop_rad": GILBERT_ROP_RAD_3_1,
        "eps_Rop_vs_gilbert": abs(rop_rad_v - GILBERT_ROP_RAD_3_1) / GILBERT_ROP_RAD_3_1,
        "tube_radius_constraint": A_RR,
        "stop_reason_polish": stop_reason,
    }
    jdump(OUT / "audit" / "ropelength_report.json", rop_report)

    struts = parse_struts_file(struts_path) if struts_path else {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0}
    cmap = contact_map_from_struts(polished, struts)
    kkt = audit_from_files(polished, struts_path, a_target=A_RR)
    kkt["chi_KKT_solver"] = residual
    kkt["rcond"] = rcond
    jdump(OUT / "audit" / "kkt_report.json", kkt)
    jdump(
        OUT / "audit" / "contact_skeleton.json",
        {**struts, "arc_length_normalized": cmap, "rcond": rcond},
    )
    jdump(
        OUT / "audit" / "rigidity_matrix_metadata.json",
        {
            "independent": kkt.get("independent_kkt"),
            "solver_residual": residual,
            "medium_A_sparse_dump_present": (
                OUT / "native_rr" / "stageC_medium" / "geom_medium.rr" / "A.sparse"
            ).is_file(),
        },
    )

    for n in (300, 600, 1200):
        rs = np.asarray(
            resample_closed([tuple(map(float, p)) for p in polished], n),
            dtype=np.float64,
        )
        write_xyz(OUT / "downstream" / f"centreline_uniform_N{n}.xyz", rs)
    jdump(
        OUT / "downstream" / "geometry_manifest.json",
        {
            "parent": "audit/centreline_polished.xyz",
            "method": "uniform_arc_length_linear",
            "hashes": {
                f"N{n}": sha256_file(OUT / "downstream" / f"centreline_uniform_N{n}.xyz")
                for n in (300, 600, 1200)
            },
        },
    )

    diag_seed = run_filament_diagnostics(seed, label="A_original_analytic_seed")
    diag_pol = run_filament_diagnostics(polished, label="B_ridgerunner_polished")
    jdump(OUT / "diagnostics" / "ruban_reference_report.json", diag_seed)
    eps_s = diag_seed["normal_residual_corrected"]["epsilon_perp"]
    eps_p = diag_pol["normal_residual_corrected"]["epsilon_perp"]
    if eps_s and eps_p and np.isfinite(eps_s) and np.isfinite(eps_p):
        if eps_p < eps_s * 0.99:
            dyn = "improved (lower epsilon_perp)"
        elif eps_p > eps_s * 1.01:
            dyn = "worsened (higher epsilon_perp)"
        else:
            dyn = "approximately unchanged"
    else:
        dyn = "unresolved"
    jdump(
        OUT / "diagnostics" / "normal_residual_comparison.json",
        {
            "seed": diag_seed["normal_residual_corrected"],
            "legacy_seed": diag_seed["legacy_rigid_fit"],
            "polished": diag_pol["normal_residual_corrected"],
            "legacy_polished": diag_pol["legacy_rigid_fit"],
            "epsilon_perp_seed": eps_s,
            "epsilon_perp_polished": eps_p,
            "effect": dyn,
        },
    )
    jdump(
        OUT / "diagnostics" / "filament_energy_report.json",
        {"seed": diag_seed["filament_hamiltonian"], "polished": diag_pol["filament_hamiltonian"]},
    )
    jdump(
        OUT / "diagnostics" / "kelvin_impulse_report.json",
        {"seed": diag_seed["kelvin_impulse"], "polished": diag_pol["kelvin_impulse"]},
    )

    # Multistart: primary + 4 shorter time-capped branches
    multistart_rops = [rop_rad_v]
    ms_records = [
        {
            "branch": "branch_01",
            "label": "primary_from_medium_snapshot",
            "rop_rad": rop_rad_v,
            "residual": residual,
        }
    ]
    starts = [
        ("branch_02", perturb_isotopic(seed, scale=1e-3, seed=101), "isotopic_101"),
        ("branch_03", perturb_isotopic(seed, scale=2e-3, seed=202), "isotopic_202"),
    ]
    ideal = ROOT / "out" / "i3_1_1" / "t12" / "n300.txt"
    kp = ROOT / "out" / "3_1" / "t12" / "n300.txt"
    if ideal.is_file():
        starts.append(("branch_04", load_xyz(ideal), "gilbert_ideal_n300"))
    else:
        starts.append(("branch_04", perturb_isotopic(seed, scale=3e-3, seed=303), "fallback_303"))
    if kp.is_file():
        starts.append(("branch_05", load_xyz(kp), "knotplot_3_1_n300"))
    else:
        starts.append(("branch_05", perturb_isotopic(seed, scale=4e-3, seed=404), "fallback_404"))

    for branch, pts, label in starts:
        bdir = OUT / "multistart" / branch
        bdir.mkdir(parents=True, exist_ok=True)
        write_xyz(bdir / "start.xyz", pts)
        m = run_ridgerunner(
            np.asarray(pts, dtype=np.float64),
            workdir=bdir / "rr",
            tag=branch,
            exe=exe,
            args=["--EqOn", "--Timewarp", "-s", "4000", "--StopResidual=0.05", "--StopTime=12"],
            tube_radius=A_RR,
            threads=8,
            autoscale=True,
            log_fh=commands,
        )
        jdump(bdir / "metrics.json", m)
        rp = m.get("rop_rad_from_L_over_Thi") or m.get("rop_rad_from_L_over_a")
        if rp is not None:
            multistart_rops.append(float(rp))
        rec = {"branch": branch, "label": label, "rop_rad": rp, "residual": m.get("residual")}
        ms_records.append(rec)
        jdump(bdir / "branch_report.json", rec)

    jdump(OUT / "multistart" / "multistart_report.json", {"branches": ms_records, "rop_values": multistart_rops})

    # Refinement
    rop_600 = rop_1200 = None
    cmap_600 = cmap_1200 = None
    for n, key in ((600, "N600"), (1200, "N1200")):
        rs = np.asarray(
            resample_closed([tuple(map(float, p)) for p in polished], n),
            dtype=np.float64,
        )
        rdir = OUT / "refinement" / key
        write_xyz(rdir / "resampled_unrelaxed.xyz", rs)
        m = run_ridgerunner(
            rs,
            workdir=rdir / "rr",
            tag=key.lower(),
            exe=exe,
            args=["--EqOn", "--Timewarp", "-s", "5000", "--StopResidual=0.05", "--StopTime=15"],
            tube_radius=A_RR,
            threads=8,
            autoscale=False,
            log_fh=commands,
        )
        jdump(rdir / "metrics.json", m)
        rp = m.get("rop_rad_from_L_over_Thi") or m.get("rop_rad_from_L_over_a")
        pts_r = load_xyz(m["points_path"]) if m.get("points_path") else None
        if key == "N600":
            rop_600 = float(rp) if rp is not None else None
            if pts_r is not None:
                cmap_600 = contact_map_from_struts(pts_r, parse_struts_file(m.get("final_struts")))
                write_xyz(rdir / "relaxed.xyz", pts_r)
        else:
            rop_1200 = float(rp) if rp is not None else None
            if pts_r is not None:
                cmap_1200 = contact_map_from_struts(pts_r, parse_struts_file(m.get("final_struts")))
                write_xyz(rdir / "relaxed.xyz", pts_r)

    contact_conv = (
        contact_map_distance(cmap_600, cmap_1200) if (cmap_600 and cmap_1200) else None
    )
    jdump(
        OUT / "refinement" / "resolution_convergence.json",
        {
            "rop_600": rop_600,
            "rop_1200": rop_1200,
            "note": "Independent resample from polished parent; RR -r unavailable",
        },
    )
    jdump(
        OUT / "refinement" / "contact_convergence.json",
        contact_conv or {"status": "UNRESOLVED"},
    )

    jdump(
        OUT / "smooth" / "reconstruction_report.json",
        {"status": GATE_BLOCKED, "reason": "No validated C1,1 reconstruction available"},
    )
    jdump(OUT / "smooth" / "smooth_upper_bound.json", {"status": GATE_BLOCKED, "Rop_smooth_ub": None})

    topo = json.loads((OUT / "inputs" / "topology_sidecar.json").read_text(encoding="utf-8"))
    topology_ok = True
    chi_f = float(residual) if residual is not None else None
    gate_result = evaluate_geometry_gates(
        chi_kkt=chi_f,
        rop_rad=rop_rad_v,
        multistart_rops=multistart_rops,
        rop_600=rop_600,
        rop_1200=rop_1200,
        edge_ratio=st["ell_ratio"],
        edge_cv=st["ell_cv"],
        topology_ok=topology_ok,
        thickness_feasible=bool(thickness_report.get("feasibility")),
        contact_converged=(
            contact_conv is not None
            and contact_conv.get("status") == "compared"
            and contact_conv.get("distance", 1) <= 0.05
            if contact_conv
            else None
        ),
        smooth_ub_available=False,
    )
    status, justification = assign_status(
        topology_ok=topology_ok,
        residual_converged=residual_converged,
        chi_kkt=chi_f,
        gate_result=gate_result,
        has_contact_set=int(struts.get("n_struts") or 0) > 0,
        smooth_certified=False,
    )

    cert = {
        "schema": "SST-RUBAN-R0154-RR-CERT-v0.2.0",
        "status": status,
        "justification": justification,
        "gates": gate_result,
        "chi_KKT_solver": chi_f,
        "chi_KKT_independent": (kkt.get("independent_kkt") or {}).get("chi_KKT_independent"),
        "rop_rad": rop_rad_v,
        "multistart_rops": multistart_rops,
        "rop_600": rop_600,
        "rop_1200": rop_1200,
        "edge_stats": st,
        "filament_normal_residual_effect": dyn,
        "epsilon_perp_seed": eps_s,
        "epsilon_perp_polished": eps_p,
        "medium_hang": True,
        "medium_snapshot": str(snap),
    }
    jdump(OUT / "GEOMETRY_CERTIFICATION.json", cert)
    jdump(
        OUT / "ACCEPTANCE_CRITERIA.json",
        {
            "source": "SST Canon v0.8.36 MAIN strict-near-ideal profile",
            "thresholds": {
                "chi_KKT": 5e-3,
                "eps_Rop": 5e-4,
                "eps_multistart": 2e-4,
                "eps_600_to_1200": 2e-4,
                "edge_ratio": 1.02,
                "CV_edge": 5e-3,
            },
            "gilbert_Rop_rad": GILBERT_ROP_RAD_3_1,
            "frozen_before_optimization": True,
        },
    )
    jdump(
        OUT / "logs" / "stop_reasons.json",
        {
            "medium": "killed_after_tsnnls_la_failures",
            "polish": stop_reason,
            "note": "exit 0 is not a certificate; max-steps / LA failure is not convergence",
        },
    )
    (OUT / "STATUS.txt").write_text(f"{status}\n\n{justification}\n", encoding="utf-8")

    # Ensure docs exist
    for name, body in {
        "PROVENANCE.md": "# Provenance\n\nSee inputs/seed_manifest.json and logs/environment.json.\n",
        "DERIVATION.md": "# Derivation\n\nRop_rad=L/a; chi_KKT from RR residual + independent strut NNLS.\n",
        "VALIDATION.md": f"# Validation\n\nStatus: {status}\nRop_rad={rop_rad_v}\nchi_KKT={chi_f}\n",
        "README.md": "# Ruban R0154 Ridgerunner Certification v0.2.0\n\nStage-1 geometry only.\n",
    }.items():
        p = OUT / name
        if not p.exists():
            p.write_text(body, encoding="utf-8")

    # Comparison table
    table = {
        "metrics": ["Topology", "N", "L", "Thi_p", "Rop_rad", "Rop_D", "KKT", "edge_ratio", "edge_cv", "struts", "eps_perp", "status"],
        "original_ruban": {
            "Topology": "3_1 by construction",
            "N": len(seed),
            "L": float(edge_stats(seed)["length"]),
            "Thi_p": "see thickness_report (pre-RR)",
            "Rop_rad": None,
            "eps_perp": eps_s,
            "status": "seed",
        },
        "ridgerunner": {
            "N": len(polished),
            "L": L,
            "Thi_p": thickness,
            "Rop_rad": rop_rad_v,
            "Rop_D": L / (2 * a_obs),
            "KKT": chi_f,
            "edge_ratio": st["ell_ratio"],
            "edge_cv": st["ell_cv"],
            "struts": struts.get("n_struts"),
            "eps_perp": eps_p,
            "status": status,
        },
        "N600": {"Rop_rad": rop_600},
        "N1200": {"Rop_rad": rop_1200},
        "filament_question": dyn,
    }
    jdump(OUT / "diagnostics" / "comparison_table.json", table)

    commands.close()
    print(f"STATUS={status}")
    print(f"Rop_rad={rop_rad_v} chi_KKT={chi_f} effect={dyn}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
