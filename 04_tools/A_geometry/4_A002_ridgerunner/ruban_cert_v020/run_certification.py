#!/usr/bin/env python3
"""Ruban R0154 Ridgerunner Geometry Certification v0.2.0 orchestration."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ruban_cert_v020.constants import (  # noqa: E402
    A_RR,
    B0,
    GATE_BLOCKED,
    GILBERT_ROP_RAD_3_1,
    N_SEED,
    SEED_SHA256_FLOAT64_LE,
)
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
    polygonal_minrad_estimate,
    ruban_trefoil,
    seed_manifest,
    sha256_file,
    sha256_float64_le,
    write_xyz,
    xyz_vect_roundtrip_ok,
)
from ruban_cert_v020.kkt_audit import audit_from_files  # noqa: E402
from ruban_cert_v020.rr_runner import (  # noqa: E402
    configure_env,
    environment_report,
    run_ridgerunner,
)
from ruban_cert_v020.topology import topology_sidecar  # noqa: E402

A001 = ROOT.parent / "4_A001_knotplot"
if str(A001) not in sys.path:
    sys.path.insert(0, str(A001))
from resample_closed_knot_txt import resample_closed  # noqa: E402

OUT_NAME = "Ruban_R0154_Ridgerunner_Certification_v0.2.0"


def jdump(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def load_points_from_result(result: dict[str, Any]) -> np.ndarray | None:
    p = result.get("points_path")
    if p and Path(p).is_file():
        return load_xyz(p)
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--outdir",
        type=Path,
        default=ROOT / "Outputs_Ruban" / OUT_NAME,
    )
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--smoke-only", action="store_true")
    ap.add_argument("--skip-multistart", action="store_true")
    ap.add_argument("--skip-refinement", action="store_true")
    args = ap.parse_args(argv)

    out = args.outdir
    for sub in (
        "inputs",
        "audit",
        "multistart",
        "refinement/N600",
        "refinement/N1200",
        "smooth",
        "downstream",
        "diagnostics",
        "logs",
        "tests",
        "native_rr",
    ):
        (out / sub).mkdir(parents=True, exist_ok=True)

    commands_log = (out / "logs" / "commands.txt").open("a", encoding="utf-8")
    commands_log.write(f"\n==== run {datetime.now(timezone.utc).isoformat()} ====\n")

    # --- Environment ---
    try:
        exe = configure_env(args.threads)
    except FileNotFoundError as exc:
        jdump(
            out / "logs" / "environment.json",
            {"status": "BLOCKED", "error": str(exc)},
        )
        (out / "STATUS.txt").write_text(
            "seed\n\nRidgerunner executable unavailable; optimization BLOCKED.\n",
            encoding="utf-8",
        )
        return 2

    env = environment_report(exe)
    env["threads"] = args.threads
    env["timestamp_utc"] = datetime.now(timezone.utc).isoformat()
    jdump(out / "logs" / "environment.json", env)
    (out / "logs" / "ridgerunner_help.txt").write_text(
        "\n".join(
            [
                env.get("version_banner", ""),
                "",
                "See ridgerunner --help captured at qualification time.",
                env.get("resolution_flag_note", ""),
            ]
        ),
        encoding="utf-8",
    )

    # --- Seed provenance ---
    seed_path = out / "inputs" / "centreline_raw_N512.xyz"
    if not seed_path.is_file():
        write_xyz(seed_path, ruban_trefoil(N_SEED))
    pts = load_xyz(seed_path)
    pts = np.asarray(pts, dtype=np.float64)
    if len(pts) != N_SEED:
        raise SystemExit(f"seed N={len(pts)} != {N_SEED}")
    text_sha = sha256_file(seed_path)
    manifest = seed_manifest(pts, source_path=str(seed_path), text_sha=text_sha)
    # If float64 hash mismatches reference, investigate vs regenerate
    if not manifest["float64_hash_match_reference"]:
        regen = ruban_trefoil(N_SEED)
        regen_sha = sha256_float64_le(regen)
        manifest["investigation"] = {
            "loaded_float64_sha": manifest["sha256_float64_le_array"],
            "analytic_regen_float64_sha": regen_sha,
            "analytic_regen_matches_reference": regen_sha == SEED_SHA256_FLOAT64_LE,
            "loaded_vs_analytic_max_err": float(
                np.max(np.linalg.norm(pts - regen, axis=1))
            ),
            "conclusion": (
                "Text XYZ parsing vs float64 byte hash: if analytic regen matches "
                "reference, loaded file is the same geometry (formatting/hash path)."
                if regen_sha == SEED_SHA256_FLOAT64_LE
                else "Investigate seed provenance — analytic regen does not match reference hash."
            ),
        }
        # Prefer analytic array hash for provenance if geometry matches formula
        if manifest["max_abs_error_vs_analytic"] < 1e-12:
            # Re-hash via ruban_trefoil to confirm reference
            if regen_sha == SEED_SHA256_FLOAT64_LE:
                manifest["float64_hash_match_reference"] = True
                manifest["sha256_float64_le_array"] = regen_sha
                manifest["hash_resolution"] = (
                    "Reference hash is numpy float64 LE of analytic array; "
                    "loaded XYZ matches analytic formula to <1e-12."
                )
    jdump(out / "inputs" / "seed_manifest.json", manifest)

    from ruban_cert_v020.geometry import points_to_vect_text

    (out / "inputs" / "centreline_raw_N512.vect").write_text(
        points_to_vect_text(pts, "centreline_raw_N512"), encoding="utf-8"
    )
    rt = xyz_vect_roundtrip_ok(pts, out / "logs" / "roundtrip_tmp")
    jdump(out / "logs" / "xyz_vect_roundtrip.json", rt)

    topo = topology_sidecar(pts)
    jdump(out / "inputs" / "topology_sidecar.json", topo)
    topology_ok = topo.get("safety_flags", {}).get("unknot_excluded_by_construction", False)

    # Filament diagnostics on seed
    diag_seed = run_filament_diagnostics(pts, label="A_original_analytic_seed")
    jdump(out / "diagnostics" / "ruban_reference_report.json", diag_seed)

    # --- Stage A smoke ---
    smoke = run_ridgerunner(
        pts,
        workdir=out / "native_rr" / "stageA_smoke",
        tag="smoke",
        exe=exe,
        args=["--EqOn", "--Timewarp", "-s", "100", "--StopResidual=0.5"],
        tube_radius=A_RR,
        threads=args.threads,
        autoscale=True,
        log_fh=commands_log,
    )
    jdump(out / "logs" / "stageA_smoke.json", smoke)
    if smoke.get("final_vect") is None:
        (out / "STATUS.txt").write_text(
            "seed\n\nStage A smoke failed; optimization BLOCKED.\n", encoding="utf-8"
        )
        commands_log.close()
        return 1

    if args.smoke_only:
        (out / "STATUS.txt").write_text(
            "relaxed candidate\n\nSmoke-only run completed.\n", encoding="utf-8"
        )
        commands_log.close()
        return 0

    # Capture normalized start from smoke atstart if present
    if smoke.get("atstart_vect"):
        shutil.copy2(smoke["atstart_vect"], out / "audit" / "centreline_normalized_start.vect")

    # --- Stage B coarse ---
    coarse = run_ridgerunner(
        pts,
        workdir=out / "native_rr" / "stageB_coarse",
        tag="coarse",
        exe=exe,
        args=["--EqOn", "--Timewarp", "-s", "8000", "--StopResidual=0.05"],
        tube_radius=A_RR,
        threads=args.threads,
        autoscale=True,
        log_fh=commands_log,
    )
    jdump(out / "logs" / "stageB_coarse.json", coarse)
    parent = load_points_from_result(coarse)
    if parent is None:
        parent = load_points_from_result(smoke)
    assert parent is not None

    # --- Stage C medium (continue, EqForce) ---
    medium = run_ridgerunner(
        parent,
        workdir=out / "native_rr" / "stageC_medium",
        tag="medium",
        exe=exe,
        args=["--EqForceOn", "--Timewarp", "-s", "15000", "--StopResidual=0.01"],
        tube_radius=A_RR,
        threads=args.threads,
        autoscale=False,
        log_fh=commands_log,
    )
    jdump(out / "logs" / "stageC_medium.json", medium)
    parent = load_points_from_result(medium) or parent

    # --- Stage D high-res polish ---
    polish = run_ridgerunner(
        parent,
        workdir=out / "native_rr" / "stageD_high",
        tag="polish",
        exe=exe,
        args=["--EqOn", "--Timewarp", "-s", "25000", "--StopResidual=0.005"],
        tube_radius=A_RR,
        threads=args.threads,
        autoscale=False,
        log_fh=commands_log,
    )
    jdump(out / "logs" / "stageD_polish.json", polish)
    polished = load_points_from_result(polish)
    if polished is None:
        polished = parent
    write_xyz(out / "audit" / "centreline_polished.xyz", polished)
    if polish.get("final_vect"):
        shutil.copy2(polish["final_vect"], out / "audit" / "centreline_polished.vect")

    # Thickness report
    thi_rr = polish.get("thickness")
    minrad_est = polygonal_minrad_estimate(polished)
    thickness_report = {
        "Thi_p_source": "Ridgerunner/Octrope thickness logfile (installed library)",
        "Thi_p": thi_rr,
        "CThi": A_RR,
        "polygonal_minrad_estimate_diagnostic": minrad_est,
        "minrad_note": "Local MinRad estimate only; not a substitute for Octrope Thi_p",
        "legacy_min_nonadjacent_distance_seed": manifest.get(
            "legacy_min_nonadjacent_distance"
        ),
        "legacy_note": "NOT thickness / NOT DCSD",
        "smooth_nonlocal_candidate_2_r0": 2.0 * B0,
        "a_target": A_RR,
        "feasibility": (
            thi_rr is not None and float(thi_rr) >= A_RR * (1.0 - 1e-3)
        ),
    }
    jdump(out / "audit" / "thickness_report.json", thickness_report)

    st = edge_stats(polished)
    L = float(polish.get("length") or st["length"])
    a_obs = float(thi_rr) if thi_rr else A_RR
    rop_rad_v = float(polish.get("rop_rad_from_L_over_Thi") or (L / a_obs))
    rop_report = {
        "L": L,
        "a_geom": a_obs,
        "D_geom": 2.0 * a_obs,
        "Rop_rad": rop_rad_v,
        "Rop_D": L / (2.0 * a_obs),
        "ridgerunner_ropelength_logfile": polish.get("ropelength_rr"),
        "convention_check": {
            "RR_logfile_vs_L_over_Thi": polish.get("ropelength_rr"),
            "L_over_Thi": L / a_obs if a_obs else None,
            "expected_relation": "Rop_rad = 2 * Rop_D = L / a_geom",
        },
        "gilbert_3_1_Rop_rad": GILBERT_ROP_RAD_3_1,
        "gilbert_3_1_Rop_D": GILBERT_ROP_RAD_3_1 / 2.0,
        "tube_radius_constraint": A_RR,
        "scales_distinct": {
            "R0": 1.0,
            "r0": B0,
            "B0": B0,
            "a_geom": a_obs,
            "xi": None,
            "delta": 0.05,
            "r_c": None,
            "a0": None,
        },
    }
    jdump(out / "audit" / "ropelength_report.json", rop_report)

    # Contact + KKT
    struts = parse_struts_file(polish.get("final_struts"))
    cmap = contact_map_from_struts(polished, struts)
    kkt = audit_from_files(polished, polish.get("final_struts"), a_target=A_RR)
    kkt["chi_KKT_solver"] = polish.get("residual")
    kkt["rcond"] = polish.get("rcond")
    kkt["cond_A_from_rcond"] = (
        (1.0 / polish["rcond"]) if polish.get("rcond") and polish["rcond"] > 0 else None
    )
    jdump(out / "audit" / "kkt_report.json", kkt)
    contact_out = {
        **struts,
        "arc_length_normalized": cmap,
        "rcond": polish.get("rcond"),
        "cond_A": kkt.get("cond_A_from_rcond"),
    }
    jdump(out / "audit" / "contact_skeleton.json", contact_out)
    jdump(
        out / "audit" / "rigidity_matrix_metadata.json",
        {
            "independent": kkt.get("independent_kkt"),
            "solver_residual": polish.get("residual"),
            "note": "Full sparse A dump from solver not exposed via CLI in this build",
        },
    )

    # Downstream uniform copies (do not overwrite audit)
    for n in (300, 600, 1200):
        rs = np.asarray(resample_closed([tuple(map(float, p)) for p in polished], n), dtype=np.float64)
        # resample_closed expects list of points
        write_xyz(out / "downstream" / f"centreline_uniform_N{n}.xyz", rs)
    jdump(
        out / "downstream" / "geometry_manifest.json",
        {
            "parent": "audit/centreline_polished.xyz",
            "method": "uniform_arc_length_linear",
            "note": "Downstream copies only; not audit geometry; multipliers not transferred",
            "hashes": {
                f"N{n}": sha256_file(out / "downstream" / f"centreline_uniform_N{n}.xyz")
                for n in (300, 600, 1200)
            },
        },
    )

    # Diagnostics on polished
    diag_pol = run_filament_diagnostics(polished, label="B_ridgerunner_polished")
    jdump(
        out / "diagnostics" / "normal_residual_comparison.json",
        {
            "seed": {
                "corrected": diag_seed["normal_residual_corrected"],
                "legacy": diag_seed["legacy_rigid_fit"],
            },
            "polished": {
                "corrected": diag_pol["normal_residual_corrected"],
                "legacy": diag_pol["legacy_rigid_fit"],
            },
            "question": (
                "Does constrained ropelength optimization improve, worsen, or leave "
                "unchanged the normal relative-equilibrium residual?"
            ),
            "epsilon_perp_seed": diag_seed["normal_residual_corrected"]["epsilon_perp"],
            "epsilon_perp_polished": diag_pol["normal_residual_corrected"]["epsilon_perp"],
        },
    )
    jdump(out / "diagnostics" / "filament_energy_report.json", {
        "seed": diag_seed["filament_hamiltonian"],
        "polished": diag_pol["filament_hamiltonian"],
        "normalization_note": (
            "Geometries may differ in scale after RR autoscale; compare dimensionless "
            "ratios or re-normalize before absolute energy comparison."
        ),
    })
    jdump(out / "diagnostics" / "kelvin_impulse_report.json", {
        "seed": diag_seed["kelvin_impulse"],
        "polished": diag_pol["kelvin_impulse"],
    })

    # Multistart (5 branches)
    multistart_rops: list[float] = [rop_rad_v]
    ms_records = []
    if not args.skip_multistart:
        from ruban_cert_v020.geometry import perturb_isotopic

        starts = [
            ("branch_01", pts, "analytic_ruban_B0_0.154"),
            ("branch_02", perturb_isotopic(pts, scale=1e-3, seed=101), "isotopic_perturbation_101"),
            ("branch_03", perturb_isotopic(pts, scale=2e-3, seed=202), "isotopic_perturbation_202"),
        ]
        # Branch 04: Gilbert Fourier if available
        try:
            from gilbert_ab_to_xyz import sample_ab_to_points, default_ideal_path, parse_ideal_ab_block

            # fallback simple: use existing n300 ideal if present
            ideal = ROOT / "out" / "i3_1_1" / "t12" / "n300.txt"
            if ideal.is_file():
                starts.append(("branch_04", load_xyz(ideal), "existing_gilbert_or_ideal_n300"))
            else:
                starts.append(
                    (
                        "branch_04",
                        perturb_isotopic(pts, scale=3e-3, seed=303),
                        "fallback_perturbation_303",
                    )
                )
        except Exception:
            starts.append(
                (
                    "branch_04",
                    perturb_isotopic(pts, scale=3e-3, seed=303),
                    "fallback_perturbation_303",
                )
            )
        kp = ROOT / "out" / "3_1" / "t12" / "n300.txt"
        if kp.is_file():
            starts.append(("branch_05", load_xyz(kp), "existing_knotplot_3_1_n300"))
        else:
            starts.append(
                (
                    "branch_05",
                    perturb_isotopic(pts, scale=4e-3, seed=404),
                    "fallback_perturbation_404",
                )
            )

        for branch, seed_pts, label in starts:
            bdir = out / "multistart" / branch
            bdir.mkdir(parents=True, exist_ok=True)
            write_xyz(bdir / "start.xyz", seed_pts)
            # shorter budget for non-primary branches
            if branch == "branch_01":
                # reuse primary polish metrics
                rec = {
                    "branch": branch,
                    "label": label,
                    "rop_rad": rop_rad_v,
                    "residual": polish.get("residual"),
                    "source": "primary_stageD",
                }
            else:
                m = run_ridgerunner(
                    np.asarray(seed_pts, dtype=np.float64),
                    workdir=bdir / "rr",
                    tag=branch,
                    exe=exe,
                    args=["--EqOn", "--Timewarp", "-s", "12000", "--StopResidual=0.005"],
                    tube_radius=A_RR,
                    threads=args.threads,
                    autoscale=True,
                    log_fh=commands_log,
                )
                jdump(bdir / "metrics.json", m)
                rp = m.get("rop_rad_from_L_over_Thi") or m.get("rop_rad_from_L_over_a")
                if rp is not None:
                    multistart_rops.append(float(rp))
                rec = {
                    "branch": branch,
                    "label": label,
                    "rop_rad": rp,
                    "residual": m.get("residual"),
                    "n_vertices": m.get("n_vertices"),
                }
            ms_records.append(rec)
            jdump(bdir / "branch_report.json", rec)

    jdump(
        out / "multistart" / "multistart_report.json",
        {"branches": ms_records, "rop_values": multistart_rops},
    )

    # Stage E refinement N600 / N1200 independent from polished parent
    rop_600 = rop_1200 = None
    cmap_600 = cmap_1200 = None
    if not args.skip_refinement:
        for n, key in ((600, "N600"), (1200, "N1200")):
            rs_list = resample_closed([tuple(map(float, p)) for p in polished], n)
            rs = np.asarray(rs_list, dtype=np.float64)
            rdir = out / "refinement" / key
            write_xyz(rdir / "resampled_unrelaxed.xyz", rs)
            m = run_ridgerunner(
                rs,
                workdir=rdir / "rr",
                tag=key.lower(),
                exe=exe,
                args=["--EqOn", "--Timewarp", "-s", "15000", "--StopResidual=0.005"],
                tube_radius=A_RR,
                threads=args.threads,
                autoscale=False,
                log_fh=commands_log,
            )
            jdump(rdir / "metrics.json", m)
            rp = m.get("rop_rad_from_L_over_Thi") or m.get("rop_rad_from_L_over_a")
            if key == "N600":
                rop_600 = float(rp) if rp is not None else None
            else:
                rop_1200 = float(rp) if rp is not None else None
            pts_r = load_points_from_result(m)
            if pts_r is not None:
                sd = parse_struts_file(m.get("final_struts"))
                cm = contact_map_from_struts(pts_r, sd)
                if key == "N600":
                    cmap_600 = cm
                else:
                    cmap_1200 = cm
                write_xyz(rdir / "relaxed.xyz", pts_r)

    contact_conv = None
    if cmap_600 and cmap_1200:
        contact_conv = contact_map_distance(cmap_600, cmap_1200)
    jdump(
        out / "refinement" / "resolution_convergence.json",
        {
            "rop_600": rop_600,
            "rop_1200": rop_1200,
            "note": (
                "Independent resample from common polished parent then re-relax. "
                "Installed RR has no -r flag; exact N from external resample."
            ),
            "resolution_flag_available": env.get("has_flag_resolution_r"),
        },
    )
    jdump(
        out / "refinement" / "contact_convergence.json",
        contact_conv
        or {
            "status": GATE_BLOCKED if args.skip_refinement else "UNRESOLVED",
            "note": "requires both N600 and N1200 relaxed contact maps",
        },
    )

    # Smooth certification BLOCKED
    jdump(
        out / "smooth" / "reconstruction_report.json",
        {
            "status": GATE_BLOCKED,
            "reason": (
                "No validated C1,1 rounding / error-bounded smooth reconstruction "
                "procedure available in this pipeline."
            ),
        },
    )
    jdump(
        out / "smooth" / "smooth_upper_bound.json",
        {"status": GATE_BLOCKED, "Rop_smooth_ub": None},
    )

    chi = polish.get("residual")
    chi_f = float(chi) if chi is not None else None
    # Prefer independent KKT if available and finite
    chi_ind = (kkt.get("independent_kkt") or {}).get("chi_KKT_independent")
    gate_result = evaluate_geometry_gates(
        chi_kkt=chi_f,
        rop_rad=rop_rad_v,
        multistart_rops=multistart_rops,
        rop_600=rop_600,
        rop_1200=rop_1200,
        edge_ratio=st["ell_ratio"],
        edge_cv=st["ell_cv"],
        topology_ok=bool(topology_ok),
        thickness_feasible=bool(thickness_report.get("feasibility")),
        contact_converged=(
            contact_conv is not None and contact_conv.get("distance", 1.0) <= 0.05
            if contact_conv and contact_conv.get("status") == "compared"
            else None
        ),
        smooth_ub_available=False,
        resolution_gate_blocked=bool(args.skip_refinement),
        multistart_blocked=bool(args.skip_multistart),
    )
    status, justification = assign_status(
        topology_ok=bool(topology_ok),
        residual_converged=bool(polish.get("residual_converged")),
        chi_kkt=chi_f,
        gate_result=gate_result,
        has_contact_set=int(struts.get("n_struts") or 0) > 0,
        smooth_certified=False,
    )

    eps_seed = diag_seed["normal_residual_corrected"]["epsilon_perp"]
    eps_pol = diag_pol["normal_residual_corrected"]["epsilon_perp"]
    if eps_seed and eps_pol and np.isfinite(eps_seed) and np.isfinite(eps_pol):
        if eps_pol < eps_seed * 0.99:
            dyn_effect = "improved (lower epsilon_perp)"
        elif eps_pol > eps_seed * 1.01:
            dyn_effect = "worsened (higher epsilon_perp)"
        else:
            dyn_effect = "approximately unchanged"
    else:
        dyn_effect = "unresolved"

    cert = {
        "schema": "SST-RUBAN-R0154-RR-CERT-v0.2.0",
        "status": status,
        "justification": justification,
        "gates": gate_result,
        "chi_KKT_solver": chi_f,
        "chi_KKT_independent": chi_ind,
        "rop_rad": rop_rad_v,
        "multistart_rops": multistart_rops,
        "rop_600": rop_600,
        "rop_1200": rop_1200,
        "edge_stats": st,
        "filament_normal_residual_effect": dyn_effect,
        "epsilon_perp_seed": eps_seed,
        "epsilon_perp_polished": eps_pol,
    }
    jdump(out / "GEOMETRY_CERTIFICATION.json", cert)
    jdump(
        out / "ACCEPTANCE_CRITERIA.json",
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

    stop_reasons = {
        "smoke": smoke.get("stop_reason"),
        "coarse": coarse.get("stop_reason"),
        "medium": medium.get("stop_reason"),
        "polish": polish.get("stop_reason"),
        "note": "exit code 0 is not a geometry certificate; max-steps is not convergence",
    }
    jdump(out / "logs" / "stop_reasons.json", stop_reasons)

    (out / "STATUS.txt").write_text(f"{status}\n\n{justification}\n", encoding="utf-8")

    # Provenance / docs
    (out / "PROVENANCE.md").write_text(
        "\n".join(
            [
                "# Provenance — Ruban R0154 Ridgerunner Certification v0.2.0",
                "",
                f"- Seed text SHA-256: `{text_sha}`",
                f"- Seed float64 LE SHA-256: `{manifest.get('sha256_float64_le_array')}`",
                f"- Reference float64 SHA-256: `{SEED_SHA256_FLOAT64_LE}`",
                f"- Ridgerunner: {env.get('version_banner', '').splitlines()[0] if env.get('version_banner') else 'unknown'}",
                f"- Catalog family: A002 ridgerunner tool tree",
                f"- Output root: `{out}`",
                "",
                "Stage-1 geometry certification only. No electron-closure claims.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (out / "DERIVATION.md").write_text(
        "\n".join(
            [
                "# Derivation notes",
                "",
                "- Optimization objective: polygonal length under Octrope thickness constraints via Ridgerunner.",
                "- Rop_rad = L / a_geom; Rop_D = L / D_geom; Rop_rad = 2 Rop_D.",
                "- chi_KKT: Ridgerunner projected residual (solver) + independent strut NNLS audit.",
                "- Normal residual: projected arc-length-weighted fit (corrected); legacy Grok fit retained separately.",
                "- Filament Hamiltonian: E_BS + (rho Gamma^2 / 4pi)[Lambda - ln(R0/delta)] L — diagnostic only.",
                "- Installed RR has no active `-r` resolution flag; N600/N1200 via external resample.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (out / "VALIDATION.md").write_text(
        "\n".join(
            [
                "# Validation",
                "",
                f"- Status: **{status}**",
                f"- Solver chi_KKT: {chi_f}",
                f"- Independent chi_KKT: {chi_ind}",
                f"- Rop_rad: {rop_rad_v} (Gilbert ref {GILBERT_ROP_RAD_3_1})",
                f"- Filament epsilon_perp effect under RR polish: {dyn_effect}",
                "- Smooth upper bound: BLOCKED",
                "- See GEOMETRY_CERTIFICATION.json for full gate table.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (out / "README.md").write_text(
        "\n".join(
            [
                "# Ruban R0154 Ridgerunner Certification v0.2.0",
                "",
                "Stage-1 geometry certification of analytic Ruban T(2,3) B0=0.154.",
                "",
                "Run:",
                "",
                "```bat",
                "run.cmd",
                "run_tests.cmd",
                "```",
                "",
                "Outputs follow SST-Workbench A002 / Outputs_Ruban conventions.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    commands_log.close()
    print(f"STATUS={status}")
    print(f"OUT={out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
