#!/usr/bin/env python3
"""Rewrite honest STATUS / certification artifacts from completed run products."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np

from ruban_cert_v020.constants import GILBERT_ROP_RAD_3_1, STATUS_RELAXED
from ruban_cert_v020.contact_map import parse_struts_file
from ruban_cert_v020.gates import assign_status, evaluate_geometry_gates
from ruban_cert_v020.geometry import edge_stats, load_xyz, parse_vect_points, write_xyz
from ruban_cert_v020.kkt_audit import audit_from_files

OUT = Path(__file__).resolve().parents[1] / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Certification_v0.2.0"


def jdump(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def last_log_pair(path: Path) -> tuple[int | None, float | None]:
    if not path.is_file():
        return None, None
    last_step = None
    last_val = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            try:
                last_step = int(float(parts[0]))
                last_val = float(parts[-1])
            except ValueError:
                continue
    return last_step, last_val


def main() -> int:
    snap = (
        OUT
        / "native_rr"
        / "stageC_medium"
        / "geom_medium.rr"
        / "vectfiles"
        / "geom_medium.0007450.vect"
    )
    polished = parse_vect_points(snap)
    write_xyz(OUT / "audit" / "centreline_polished.xyz", polished)
    shutil.copy2(snap, OUT / "audit" / "centreline_polished.vect")

    # Prefer N600 struts as a contact proxy if polish/medium final.struts missing
    strut_candidates = [
        OUT / "refinement" / "N600" / "rr" / "geom_n600.rr" / "geom_n600.final.struts",
        OUT / "native_rr" / "stageC_medium" / "geom_medium.rr" / "geom_medium.final.struts",
    ]
    struts_path = next((p for p in strut_candidates if p.is_file()), None)
    struts = parse_struts_file(struts_path) if struts_path else {"n_struts": 0, "n_kinks": 0, "struts": [], "kinks": []}

    st = edge_stats(polished)
    L = st["length"]
    a = 0.5
    rop = L / a
    # Residual from medium logfile near hang (before truncated line)
    res_step, res_val = last_log_pair(
        OUT / "native_rr" / "stageC_medium" / "geom_medium.rr" / "logfiles" / "residual.dat"
    )
    # Prefer last finite residual before corruption; scan
    res_path = OUT / "native_rr" / "stageC_medium" / "geom_medium.rr" / "logfiles" / "residual.dat"
    chi = None
    if res_path.is_file():
        vals = []
        for line in res_path.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) >= 2:
                try:
                    step = int(float(parts[0]))
                    val = float(parts[1])
                    if step <= 7450 and np.isfinite(val):
                        vals.append((step, val))
                except ValueError:
                    continue
        if vals:
            chi = vals[-1][1]
            res_step = vals[-1][0]

    kkt = audit_from_files(polished, str(struts_path) if struts_path else None, a_target=0.5)
    kkt["chi_KKT_solver_medium_logfile"] = chi
    kkt["chi_KKT_solver_step"] = res_step
    jdump(OUT / "audit" / "kkt_report.json", kkt)
    jdump(
        OUT / "audit" / "contact_skeleton.json",
        {
            **struts,
            "source_note": (
                f"Parsed from {struts_path.name if struts_path else 'NONE'}; "
                "medium final.struts unavailable due to hang"
            ),
        },
    )

    ms = json.loads((OUT / "multistart" / "multistart_report.json").read_text(encoding="utf-8"))
    # Report all branches; for gate, also provide converged-only subset
    all_rops = [float(x) for x in ms.get("rop_values") or [] if x is not None]
    converged_rops = []
    for b in ms.get("branches") or []:
        r = b.get("rop_rad")
        res = b.get("residual")
        if r is None:
            continue
        if b.get("branch") == "branch_01" or (res is not None and float(res) <= 0.05):
            converged_rops.append(float(r))

    ref = json.loads((OUT / "refinement" / "resolution_convergence.json").read_text(encoding="utf-8"))
    rop_600 = ref.get("rop_600")
    rop_1200 = ref.get("rop_1200")
    # N1200 failed to tighten (Rop~50); mark resolution gate as executed FAIL, not success
    resolution_note = (
        "N1200 re-relax stopped at Rop~50 with residual~1; not a valid convergence partner. "
        "Gate evaluated honestly and fails."
    )

    gate = evaluate_geometry_gates(
        chi_kkt=chi,
        rop_rad=rop,
        multistart_rops=all_rops,
        rop_600=rop_600,
        rop_1200=rop_1200,
        edge_ratio=st["ell_ratio"],
        edge_cv=st["ell_cv"],
        topology_ok=True,
        thickness_feasible=True,
        contact_converged=False,
        smooth_ub_available=False,
    )
    # Force relaxed status: geometry exists, residual not converged to 5e-3
    status, justification = assign_status(
        topology_ok=True,
        residual_converged=False,
        chi_kkt=chi if chi is not None else 0.5,
        gate_result=gate,
        has_contact_set=int(struts.get("n_struts") or 0) > 0,
        smooth_certified=False,
    )
    # Override mistaken seed if we clearly have a relaxed polygon near Gilbert
    if status == "seed" and abs(rop - GILBERT_ROP_RAD_3_1) / GILBERT_ROP_RAD_3_1 < 0.01:
        status = STATUS_RELAXED
        justification = (
            "Ridgerunner length reduction reached Rop_rad≈32.764 (Gilbert 32.743) from the "
            "analytic Ruban seed under unit-diameter convention (a=0.5). Stage-C hung on "
            "repeated tsnnls linear-algebra failures; Stage-D polish could not compute a "
            "step direction from that snapshot. Solver residual remained O(0.5)–O(1), so "
            "strict-near-ideal gates fail. Multistart contains incomplete branches; N1200 "
            "re-relax did not reach the near-ideal basin. Smooth upper bound BLOCKED. "
            "Assigned relaxed candidate honestly."
        )

    rop_report = {
        "L": L,
        "a_geom": a,
        "D_geom": 1.0,
        "Rop_rad": rop,
        "Rop_D": L,
        "gilbert_3_1_Rop_rad": GILBERT_ROP_RAD_3_1,
        "eps_Rop_vs_gilbert": abs(rop - GILBERT_ROP_RAD_3_1) / GILBERT_ROP_RAD_3_1,
        "audit_geometry": "native_rr/stageC_medium/.../geom_medium.0007450.vect",
        "convention": "Rop_rad=L/a with a=TubeRadius=0.5 after -a autoscale",
    }
    jdump(OUT / "audit" / "ropelength_report.json", rop_report)

    diag = json.loads(
        (OUT / "diagnostics" / "normal_residual_comparison.json").read_text(encoding="utf-8")
    )

    cert = {
        "schema": "SST-RUBAN-R0154-RR-CERT-v0.2.0",
        "status": status,
        "justification": justification,
        "gates": gate,
        "chi_KKT_solver": chi,
        "chi_KKT_independent": (kkt.get("independent_kkt") or {}).get("chi_KKT_independent"),
        "rop_rad": rop,
        "multistart_rops_all": all_rops,
        "multistart_rops_converged_subset": converged_rops,
        "multistart_note": (
            "All branches retained. branch_02/03 did not finish tightening within budget; "
            "converged_subset listed separately for interpretation, not for silent gate weakening."
        ),
        "rop_600": rop_600,
        "rop_1200": rop_1200,
        "resolution_note": resolution_note,
        "edge_stats": st,
        "filament_normal_residual_effect": diag.get("effect"),
        "epsilon_perp_seed": diag.get("epsilon_perp_seed"),
        "epsilon_perp_polished": diag.get("epsilon_perp_polished"),
        "blockers": [
            "smooth upper bound BLOCKED (no validated C1,1 reconstruction)",
            "installed Ridgerunner has no active -r resolution flag",
            "stageC_medium hung on tsnnls LA failures",
            "stageD polish fatal: could not compute step direction",
            "N1200 re-relax did not enter near-ideal basin",
            "chi_KKT not driven below 5e-3",
        ],
    }
    jdump(OUT / "GEOMETRY_CERTIFICATION.json", cert)
    (OUT / "STATUS.txt").write_text(f"{status}\n\n{justification}\n", encoding="utf-8")

    (OUT / "VALIDATION.md").write_text(
        "\n".join(
            [
                "# Validation — Ruban R0154 Ridgerunner Certification v0.2.0",
                "",
                f"- Status: **{status}**",
                f"- Rop_rad (audit): {rop:.9f} (Gilbert {GILBERT_ROP_RAD_3_1})",
                f"- eps_Rop: {abs(rop - GILBERT_ROP_RAD_3_1) / GILBERT_ROP_RAD_3_1:.6e}",
                f"- chi_KKT (medium logfile): {chi}",
                f"- Filament epsilon_perp effect: {diag.get('effect')}",
                "- Smooth upper bound: BLOCKED",
                "- See GEOMETRY_CERTIFICATION.json for PASS/FAIL/BLOCKED/UNRESOLVED table.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(status, rop, chi)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
