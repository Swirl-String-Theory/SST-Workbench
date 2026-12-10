#!/usr/bin/env python3
"""Scale covariance plus thickness-matched Protocol C. Ratios are not PASS."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import load_xyz, parse_vect_points, total_length  # noqa: E402
from ruban_research_v030.remesh import equidistribute  # noqa: E402
from ruban_research_v031.constants import HIST_SCALE_MEAN_ABS_V  # noqa: E402
from ruban_research_v031.evidence import jdump  # noqa: E402
from ruban_research_v031.hydro_repair import _curve_scale_table, _gpu_lane, _protocol_pair  # noqa: E402
from ruban_research_v031.hydro_velocity import legacy_velocity_reference  # noqa: E402
from ruban_research_v031.projected_fit import validate_projected_fit_cases  # noqa: E402
from ruban_research_v032.constants import (  # noqa: E402
    A_TARGET,
    DELTA0,
    ENERGY_SCALE_REL_MAX,
    EPS_PERP_SCALE_ABS_MAX,
    EV_POINTWISE_MAX,
    EXEC_EXECUTED,
    EXEC_NOT,
    GATE_FAIL,
    GATE_PASS,
    GATE_UNRESOLVED,
    IMPULSE_SCALE_REL_MAX,
    LAMBDA0,
    QUADRATURE_N,
    R0_REF,
    REG_DELTA_OVER_THI,
    ROP_SCALE_REL_MAX,
    SCALES,
)
from ruban_research_v032.full_thickness import measure_full_thickness  # noqa: E402
from ruban_research_v032.hydro_protocol import protocol_c_gate, quadrature_gate, regularisation_gate  # noqa: E402
from ruban_research_v032.paths import OUT, SEED_XYZ, T05_FULL_VECT  # noqa: E402


def _rel(a: float, b: float) -> float | None:
    if b == 0 or not np.isfinite(a) or not np.isfinite(b):
        return None
    return abs(a - b) / abs(b)


def _scale_ok(table: dict) -> bool:
    return (
        table["corrected_max_Ev"] <= EV_POINTWISE_MAX
        and table["corrected_max_eps_abs"] <= EPS_PERP_SCALE_ABS_MAX
        and table["corrected_max_energy_rel"] <= ENERGY_SCALE_REL_MAX
        and table["corrected_max_impulse_rel"] <= IMPULSE_SCALE_REL_MAX
        and table["corrected_max_rop_rel"] <= ROP_SCALE_REL_MAX
    )


def _gpu_visibility() -> dict:
    lane = _gpu_lane()
    visible = None
    try:
        proc = subprocess.run(["sycl-ls"], capture_output=True, text=True, timeout=30)
        text = (proc.stdout or "") + (proc.stderr or "")
        visible = "A770" in text or "Arc" in text
        lane["sycl_ls_returncode"] = proc.returncode
        lane["arc_a770_string_visible"] = visible
    except Exception as exc:
        lane["sycl_ls_error"] = type(exc).__name__
        lane["arc_a770_string_visible"] = None
    lane["gpu_science"] = {
        "execution_state": EXEC_NOT,
        "scientific_status": "NOT_EXECUTED",
        "reason": "No filament kernel was launched. Device visibility is not a residual.",
    }
    return lane


def main() -> int:
    hydro = OUT / "hydrodynamics"
    done = hydro / "hydrodynamic_comparison.json"
    if done.is_file() and "--force" not in sys.argv:
        print("hydro already measured", flush=True)
        return 0
    seed = load_xyz(SEED_XYZ)
    relaxed = parse_vect_points(T05_FULL_VECT)
    print("legacy scale reproduction", flush=True)
    legacy_rows = []
    for scale in SCALES:
        vel = legacy_velocity_reference(seed * scale, delta=DELTA0 * scale, lam=LAMBDA0)
        mean_v = float(np.mean(np.linalg.norm(vel, axis=1)))
        hist = HIST_SCALE_MEAN_ABS_V[float(scale)]
        legacy_rows.append({"scale": scale, "mean_abs_v": mean_v, "rel_diff_vs_historical": _rel(mean_v, hist)})
    unit_mean = next(r["mean_abs_v"] for r in legacy_rows if r["scale"] == 1.0)
    max_rel = max(abs(r["mean_abs_v"] * r["scale"] - unit_mean) / unit_mean for r in legacy_rows)
    print("scale covariance tables", flush=True)
    seed_table = _curve_scale_table(seed, "analytic_seed")
    t05_table = _curve_scale_table(relaxed, "T05_full")
    jdump(hydro / "scale_covariance_report.json", {
        "analytic_seed": seed_table,
        "T05_full": t05_table,
        "summary": {
            "legacy_max_rel": max_rel,
            "corrected_max_Ev": max(seed_table["corrected_max_Ev"], t05_table["corrected_max_Ev"]),
        },
        "rop_proxy_note": "Rop_rad_proxy inside the v0.3.1 scale table uses MinRad and is not Thi_full.",
    })
    print("full thickness for protocol C", flush=True)
    thi_seed = measure_full_thickness(seed)
    thi_t05 = measure_full_thickness(relaxed)
    protocol_c = {"execution_state": EXEC_NOT, "reason": "full thickness missing"}
    seed_c = relaxed_c = None
    r0_c = None
    if thi_seed.get("Thi_full") and thi_t05.get("Thi_full"):
        s_seed = A_TARGET / float(thi_seed["Thi_full"])
        s_t05 = A_TARGET / float(thi_t05["Thi_full"])
        seed_c = seed * s_seed
        relaxed_c = relaxed * s_t05
        r0_c = R0_REF * s_seed
        delta_c = DELTA0 * A_TARGET / R0_REF
        protocol_c = _protocol_pair(seed_c, relaxed_c, delta=delta_c, r0=r0_c, correction="corrected")
        protocol_c.update({
            "name": "C_matched_full_thickness_a_star",
            "a_star": A_TARGET,
            "scale_ruban": s_seed,
            "scale_T05": s_t05,
            "Thi_full_ruban": thi_seed["Thi_full"],
            "Thi_full_T05": thi_t05["Thi_full"],
            "Thi_ruban_status": thi_seed["completeness_status"],
            "Thi_T05_status": thi_t05["completeness_status"],
            "delta": delta_c,
            "R0_shared": r0_c,
            "used_minrad_as_thickness": False,
            "execution_state": EXEC_EXECUTED,
            "note": "Both curves scaled by a*/Thi_full. Shared delta and shared R0. This is not a Canon PASS.",
        })
    l_ref = total_length(relaxed)
    l_seed = total_length(seed)
    protocol_b = _protocol_pair(seed * (l_ref / l_seed), relaxed, delta=DELTA0 * (l_ref / l_seed), r0=R0_REF * (l_ref / l_seed), correction="corrected")
    protocol_b["name"] = "B_matched_length"
    protocol_b["execution_state"] = EXEC_EXECUTED
    reg_rows = []
    quad = {"Ruban": [], "T05": []}
    if seed_c is not None and r0_c is not None:
        print("regularisation and quadrature", flush=True)
        for ratio in REG_DELTA_OVER_THI:
            delta = ratio * A_TARGET
            pair = _protocol_pair(seed_c, relaxed_c, delta=delta, r0=r0_c, correction="corrected")
            reg_rows.append({"delta_over_a_star": ratio, "R_hydro": pair["R_hydro_T05_over_Ruban"]})
        for label, curve in (("Ruban", seed_c), ("T05", relaxed_c)):
            for n in QUADRATURE_N:
                sampled = curve if len(curve) == n else equidistribute(curve, n)
                pair_eps = _protocol_pair(sampled, sampled, delta=DELTA0 * A_TARGET, r0=r0_c, correction="corrected")
                quad[label].append({"N": n, "epsilon_perp": pair_eps["ruban"]["epsilon_perp"]})
    fit = validate_projected_fit_cases(n=48)
    gates = {
        "H-HYDRO-LENGTH": {
            "scientific_status": GATE_UNRESOLVED,
            "execution_state": EXEC_EXECUTED,
            "measured": protocol_b.get("R_hydro_T05_over_Ruban"),
            "reason": "Length-matched ratio measured. No Canon threshold promotes it to PASS.",
        },
        "H-HYDRO-THICKNESS": protocol_c_gate(
            {
                "Thi_full": None if not isinstance(protocol_c, dict) else protocol_c.get("Thi_full_T05"),
                "completeness_status": None if not isinstance(protocol_c, dict) else protocol_c.get("Thi_T05_status"),
                "used_minrad_as_thickness": not (isinstance(protocol_c, dict) and protocol_c.get("execution_state") == EXEC_EXECUTED),
            },
            None if not isinstance(protocol_c, dict) else protocol_c.get("R_hydro_T05_over_Ruban"),
        ),
        "H-HYDRO-REGULARISATION": regularisation_gate([r["R_hydro"] for r in reg_rows]),
        "H-HYDRO-QUADRATURE": quadrature_gate(
            {k: [row["epsilon_perp"] for row in rows] for k, rows in quad.items()},
            required=("Ruban", "T05"),
        ),
        "H-SCALE": {
            "scientific_status": GATE_PASS if _scale_ok(seed_table) and _scale_ok(t05_table) else GATE_FAIL,
            "execution_state": EXEC_EXECUTED,
            "measured": {
                "legacy_max_rel": max_rel,
                "corrected_max_Ev_seed": seed_table["corrected_max_Ev"],
                "corrected_max_Ev_T05": t05_table["corrected_max_Ev"],
            },
            "reason": "Corrected Lambda-ln(R0/delta) covariance against the frozen software tolerances.",
        },
    }
    backend = _gpu_visibility()
    jdump(hydro / "matched_thickness_comparison.json", protocol_c)
    jdump(hydro / "matched_length_comparison.json", protocol_b)
    jdump(hydro / "regularisation_sensitivity.json", {"ladder": reg_rows})
    jdump(hydro / "quadrature_ladder.json", quad)
    jdump(hydro / "projected_normal_fit_validation.json", {"all_ok": fit.get("all_ok"), "n": len(fit.get("cases") or [])})
    jdump(hydro / "backend_validation.json", backend)
    jdump(hydro / "hydro_gates.json", gates)
    jdump(hydro / "hydrodynamic_comparison.json", {
        "protocol_B_matched_length": {"R_hydro": protocol_b.get("R_hydro_T05_over_Ruban"), "execution_state": EXEC_EXECUTED},
        "protocol_C_matched_full_thickness": {
            "R_hydro": None if not isinstance(protocol_c, dict) else protocol_c.get("R_hydro_T05_over_Ruban"),
            "scale_ruban": None if not isinstance(protocol_c, dict) else protocol_c.get("scale_ruban"),
            "scale_T05": None if not isinstance(protocol_c, dict) else protocol_c.get("scale_T05"),
            "execution_state": None if not isinstance(protocol_c, dict) else protocol_c.get("execution_state"),
        },
        "gates": {k: {"scientific_status": v["scientific_status"], "execution_state": v["execution_state"]} for k, v in gates.items()},
        "gpu_science": "NOT_EXECUTED",
    })
    print("protocol C", None if not isinstance(protocol_c, dict) else protocol_c.get("R_hydro_T05_over_Ruban"), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
