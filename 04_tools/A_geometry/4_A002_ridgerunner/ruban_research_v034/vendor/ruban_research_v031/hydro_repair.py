#!/usr/bin/env python3
"""Reproduce the legacy scale failure and evaluate the corrected filament law."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import edge_stats, load_xyz, parse_vect_points, total_length  # noqa: E402
from ruban_cert_v020.normal_residual import normal_relative_equilibrium  # noqa: E402
from ruban_research_v030.remesh import equidistribute  # noqa: E402
from ruban_research_v031.constants import (  # noqa: E402
    DELTA0,
    ENERGY_SCALE_REL_MAX,
    EPS_PERP_SCALE_ABS_MAX,
    EV_POINTWISE_MAX,
    EXEC_EXECUTED,
    EXEC_NOT,
    GATE_BLOCKED,
    GATE_FAIL,
    GATE_PASS,
    GATE_UNRESOLVED,
    HIST_LEGACY_SCALE_MAX_REL_DEV,
    HIST_SCALE_MEAN_ABS_V,
    IMPULSE_SCALE_REL_MAX,
    LAMBDA0,
    R0_REF,
    REG_DELTA_OVER_THI,
    ROP_SCALE_REL_MAX,
    SCALES,
)
from ruban_research_v031.evidence import (  # noqa: E402
    independent_thickness,
    jdump,
    last_logfile_value,
    make_gate,
)
from ruban_research_v031.hydro_velocity import (  # noqa: E402
    filament_velocity,
    hamiltonian,
    impulse,
    legacy_velocity_reference,
    velocity_components,
)
from ruban_research_v031.minrad import minrad_branches_at  # noqa: E402
from ruban_research_v031.paths import OUT, SEED_XYZ, T05_FULL_STRUTS, T05_FULL_VECT  # noqa: E402
from ruban_research_v030.struts import parse_struts_file_fractional  # noqa: E402
from ruban_research_v031.projected_fit import projected_normal_fit, validate_projected_fit_cases  # noqa: E402


def _minrad(pts: np.ndarray) -> float | None:
    vals = []
    for i in range(len(pts)):
        info = minrad_branches_at(pts, i)
        if info.get("degenerate") or info.get("near_colinear"):
            continue
        if np.isfinite(info["MinRad"]):
            vals.append(float(info["MinRad"]))
    return float(min(vals)) if vals else None


def _rel(a: float, b: float) -> float | None:
    if b == 0 or not np.isfinite(a) or not np.isfinite(b):
        return None
    return abs(a - b) / abs(b)


def _ev(v_ref: np.ndarray, v_s: np.ndarray, scale: float) -> float:
    return float(np.linalg.norm(scale * v_s - v_ref) / max(float(np.linalg.norm(v_ref)), 1e-30))


def _curve_scale_table(pts: np.ndarray, label: str) -> dict:
    base_len = total_length(pts)
    rows = []
    ref = {}
    for correction in ("legacy", "corrected"):
        ref[correction] = velocity_components(
            pts, delta=DELTA0, lam=LAMBDA0, r0=R0_REF, correction=correction
        )
    for scale in SCALES:
        scaled = pts * scale
        delta = DELTA0 * scale
        r0 = R0_REF * scale
        row: dict = {"scale": scale, "L": total_length(scaled), "delta": delta, "R0_corrected": r0}
        for correction, r0_use in (("legacy", R0_REF), ("corrected", r0)):
            parts = velocity_components(
                scaled, delta=delta, lam=LAMBDA0, r0=r0_use, correction=correction
            )
            total = parts["total"]
            fit = projected_normal_fit(scaled, total)
            energy = hamiltonian(
                scaled, delta=delta, lam=LAMBDA0, r0=r0_use, correction=correction
            )
            imp = impulse(scaled)
            mean_v = float(np.mean(np.linalg.norm(total, axis=1)))
            mr = _minrad(scaled)
            rop = (total_length(scaled) / mr) if mr else None
            row[correction] = {
                "mean_abs_v": mean_v,
                "scale_times_mean_abs_v": scale * mean_v,
                "E_v_total": _ev(ref[correction]["total"], total, scale),
                "E_v_biot_savart": _ev(ref[correction]["biot_savart"], parts["biot_savart"], scale),
                "E_v_local_induction": _ev(
                    ref[correction]["local_induction"], parts["local_induction"], scale
                ),
                "ltilde": parts["ltilde"],
                "epsilon_perp": fit["epsilon_perp"],
                "epsilon_abs_error_vs_unit_scale": None,
                "energy": energy["filament_hamiltonian"],
                "impulse_magnitude": imp["impulse_magnitude"],
                "Rop_rad_proxy": rop,
                "numerical_rank": fit["numerical_rank"],
            }
        rows.append(row)
    unit = next(r for r in rows if r["scale"] == 1.0)
    for row in rows:
        for correction in ("legacy", "corrected"):
            eps = row[correction]["epsilon_perp"]
            eps1 = unit[correction]["epsilon_perp"]
            row[correction]["epsilon_abs_error_vs_unit_scale"] = (
                None if eps is None or eps1 is None else abs(eps - eps1)
            )
            row[correction]["energy_rel_error"] = _rel(
                row[correction]["energy"] / row["scale"], unit[correction]["energy"]
            )
            row[correction]["impulse_rel_error"] = _rel(
                row[correction]["impulse_magnitude"] / (row["scale"] ** 2),
                unit[correction]["impulse_magnitude"],
            )
            rop = row[correction]["Rop_rad_proxy"]
            rop1 = unit[correction]["Rop_rad_proxy"]
            row[correction]["rop_rel_error"] = None if rop is None or rop1 is None else _rel(rop, rop1)
    legacy_span = [
        abs(r["legacy"]["scale_times_mean_abs_v"] - unit["legacy"]["mean_abs_v"])
        / unit["legacy"]["mean_abs_v"]
        for r in rows
    ]
    return {
        "label": label,
        "L_unscaled": base_len,
        "rows": rows,
        "legacy_max_rel_deviation_of_scale_times_mean_v": max(legacy_span),
        "corrected_max_Ev": max(r["corrected"]["E_v_total"] for r in rows),
        "legacy_max_Ev": max(r["legacy"]["E_v_total"] for r in rows),
        "corrected_max_eps_abs": max(
            r["corrected"]["epsilon_abs_error_vs_unit_scale"] or 0.0 for r in rows
        ),
        "corrected_max_energy_rel": max(r["corrected"]["energy_rel_error"] or 0.0 for r in rows),
        "corrected_max_impulse_rel": max(r["corrected"]["impulse_rel_error"] or 0.0 for r in rows),
        "corrected_max_rop_rel": max(
            (r["corrected"]["rop_rel_error"] or 0.0) for r in rows
        ),
    }


def _eps(pts: np.ndarray, delta: float, r0: float, correction: str) -> dict:
    vel = filament_velocity(pts, delta=delta, r0=r0, correction=correction)
    fit = projected_normal_fit(pts, vel)
    legacy_fit = normal_relative_equilibrium(pts, vel)
    return {
        "epsilon_perp": fit["epsilon_perp"],
        "epsilon_perp_legacy_normal_equations": legacy_fit["epsilon_perp"],
        "absolute_normal_rms": fit["absolute_normal_rms"],
        "numerical_rank": fit["numerical_rank"],
        "rank_deficient": fit["rank_deficient"],
        "delta": delta,
        "R0": r0,
        "correction": correction,
        "L": total_length(pts),
    }


def _protocol_pair(seed: np.ndarray, relaxed: np.ndarray, *, delta: float, r0: float, correction: str) -> dict:
    a = _eps(seed, delta, r0, correction)
    b = _eps(relaxed, delta, r0, correction)
    ratio = None
    if a["epsilon_perp"] not in (None, 0) and b["epsilon_perp"] is not None:
        ratio = b["epsilon_perp"] / a["epsilon_perp"]
    return {
        "ruban": a,
        "T05_full": b,
        "R_hydro_T05_over_Ruban": ratio,
        "ruban_lower": None if ratio is None else bool(ratio > 1.0),
    }


def _gpu_lane() -> dict:
    dpctl_ok = False
    try:
        import dpctl  # type: ignore  # noqa: F401

        dpctl_ok = True
    except Exception:
        dpctl_ok = False
    return {
        "reference_python_float64": {"execution_state": EXEC_EXECUTED, "scientific_status": GATE_PASS},
        "gpu_intel_arc": {
            "execution_state": EXEC_NOT,
            "scientific_status": GATE_BLOCKED,
            "dpctl_importable": dpctl_ok,
            "reason": (
                "No validated oneAPI/SYCL or CUDA filament kernel is executed in v0.3.1. "
                "Calling setvars.bat does not produce a GPU residual."
            ),
        },
        "gpu_cuda": {
            "execution_state": EXEC_NOT,
            "scientific_status": GATE_BLOCKED,
            "reason": "CUDA filament path not present.",
        },
        "native_ridgerunner": "CPU",
        "euler_time_evolution": {"execution_state": EXEC_NOT, "scientific_status": GATE_BLOCKED},
    }


def main() -> int:
    hydro = OUT / "hydrodynamics"
    seed = load_xyz(SEED_XYZ)
    relaxed = parse_vect_points(T05_FULL_VECT)
    print("legacy scale reproduction", flush=True)
    legacy_rows = []
    for scale in SCALES:
        vel = legacy_velocity_reference(seed * scale, delta=DELTA0 * scale, lam=LAMBDA0)
        mean_v = float(np.mean(np.linalg.norm(vel, axis=1)))
        hist = HIST_SCALE_MEAN_ABS_V[float(scale)]
        legacy_rows.append(
            {
                "scale": scale,
                "mean_abs_v": mean_v,
                "scale_times_mean_abs_v": scale * mean_v,
                "historical_mean_abs_v": hist,
                "rel_diff_vs_historical": _rel(mean_v, hist),
                "epsilon_perp_legacy_fit": normal_relative_equilibrium(seed * scale, vel)["epsilon_perp"],
            }
        )
    unit_mean = next(r["mean_abs_v"] for r in legacy_rows if r["scale"] == 1.0)
    max_rel = max(abs(r["scale_times_mean_abs_v"] - unit_mean) / unit_mean for r in legacy_rows)
    jdump(
        hydro / "legacy_hydro_regression.json",
        {
            "implementation": "ruban_cert_v020.filament.ruban_velocity",
            "curve": "analytic_seed",
            "L": total_length(seed),
            "rows": legacy_rows,
            "max_rel_deviation_scale_times_mean_v": max_rel,
            "historical_reported_max_rel_deviation": HIST_LEGACY_SCALE_MAX_REL_DEV,
            "matches_historical_means": all(
                (r["rel_diff_vs_historical"] or 1) <= 1e-6 for r in legacy_rows
            ),
            "scale_covariance_pass": False,
            "reason": "Legacy ltilde = Lambda - ln(1/delta) changes when delta scales and R0 is absent.",
        },
    )
    print("corrected scale tables", flush=True)
    seed_table = _curve_scale_table(seed, "analytic_seed")
    t05_table = _curve_scale_table(relaxed, "T05_full")
    jdump(hydro / "scale_covariance_report.json", {"analytic_seed": seed_table, "T05_full": t05_table})
    jdump(
        hydro / "velocity_component_scaling.json",
        {
            "definition": "E_v(s) = ||s v_s - v_1|| / ||v_1||",
            "thresholds": {
                "E_v": EV_POINTWISE_MAX,
                "epsilon_abs": EPS_PERP_SCALE_ABS_MAX,
                "rop_rel": ROP_SCALE_REL_MAX,
                "energy_rel": ENERGY_SCALE_REL_MAX,
                "impulse_rel": IMPULSE_SCALE_REL_MAX,
            },
            "analytic_seed": [
                {
                    "scale": r["scale"],
                    "legacy": {k: r["legacy"][k] for k in ("E_v_total", "E_v_biot_savart", "E_v_local_induction", "ltilde")},
                    "corrected": {k: r["corrected"][k] for k in ("E_v_total", "E_v_biot_savart", "E_v_local_induction", "ltilde")},
                }
                for r in seed_table["rows"]
            ],
            "T05_full": [
                {
                    "scale": r["scale"],
                    "corrected_E_v_total": r["corrected"]["E_v_total"],
                    "legacy_E_v_total": r["legacy"]["E_v_total"],
                    "corrected_E_v_biot_savart": r["corrected"]["E_v_biot_savart"],
                    "corrected_E_v_local_induction": r["corrected"]["E_v_local_induction"],
                }
                for r in t05_table["rows"]
            ],
        },
    )
    print("projected-fit validation", flush=True)
    fit_validation = validate_projected_fit_cases(n=48)
    jdump(hydro / "projected_normal_fit_validation.json", fit_validation)

    thi_seed = _minrad(seed)
    logs = T05_FULL_VECT.parent / "logfiles" / "thickness.dat"
    thi_t05_native = last_logfile_value(logs)
    strut_data = parse_struts_file_fractional(T05_FULL_STRUTS)
    thi_t05_proxy = independent_thickness(relaxed, strut_data)["Thi_p_proxy"]
    thi_t05 = float(thi_t05_native) if thi_t05_native else thi_t05_proxy

    print("matched protocols", flush=True)
    protocol_a = _protocol_pair(seed, relaxed, delta=DELTA0, r0=R0_REF, correction="legacy")
    protocol_a["name"] = "A_historical_delta_0.05_legacy_velocity"
    protocol_a["note"] = "Original geometries. delta=0.05. Legacy coefficient. R0 is not used by this velocity."

    l_ref = total_length(relaxed)
    l_seed = total_length(seed)
    seed_b = seed * (l_ref / l_seed)
    delta_b = DELTA0 * (l_ref / l_seed)
    r0_b = R0_REF * (l_ref / l_seed)
    protocol_b = _protocol_pair(seed_b, relaxed, delta=delta_b, r0=r0_b, correction="corrected")
    protocol_b["name"] = "B_matched_length"
    protocol_b["L_ref"] = l_ref
    protocol_b["delta_over_L"] = delta_b / l_ref
    protocol_b["R0"] = r0_b
    protocol_b["note"] = "Both curves have T05 length. Shared delta and shared R0 scaled from the analytic seed."

    if thi_seed and thi_t05 and thi_seed > 0 and thi_t05 > 0:
        thi_ref = float(thi_t05)
        seed_c = seed * (thi_ref / thi_seed)
        relaxed_c = relaxed * (thi_ref / float(thi_t05))
        delta_c = 0.05 * thi_ref
        r0_c = R0_REF * (thi_ref / thi_seed)
        protocol_c = _protocol_pair(seed_c, relaxed_c, delta=delta_c, r0=r0_c, correction="corrected")
        protocol_c["Thi_ref"] = thi_ref
        protocol_c["Thi_seed_unscaled"] = thi_seed
        protocol_c["Thi_T05_unscaled"] = thi_t05
        protocol_c["Thi_T05_origin"] = "native_octrope" if thi_t05_native else "polygonal_proxy"
        protocol_c["delta_over_Thi"] = delta_c / thi_ref
        protocol_c["R0_shared"] = r0_c
        protocol_c["note"] = (
            "Thickness is the measured Thi_p, not a_target. Shared delta and shared R0. "
            "R0 is the scaled analytic reference, not a physical core radius."
        )
    else:
        seed_c = seed
        relaxed_c = relaxed
        thi_ref = None
        protocol_c = {"execution_state": EXEC_NOT, "reason": "thickness unavailable"}

    seed_d = seed / l_seed
    relaxed_d = relaxed / l_ref
    delta_d = DELTA0 / l_seed
    r0_d = R0_REF / l_seed
    protocol_d = _protocol_pair(seed_d, relaxed_d, delta=delta_d, r0=r0_d, correction="corrected")
    protocol_d["name"] = "D_unit_length_control"
    protocol_d["note"] = "Unit-length numerical control. This is not the matched-thickness protocol."

    jdump(hydro / "matched_length_comparison.json", protocol_b)
    jdump(hydro / "matched_thickness_comparison.json", protocol_c)
    jdump(
        hydro / "hydrodynamic_comparison.json",
        {
            "protocol_A_historical": protocol_a,
            "protocol_B_matched_length": protocol_b,
            "protocol_C_matched_thickness": protocol_c,
            "protocol_D_unit_length_control": protocol_d,
            "claim_limits": [
                "Instantaneous normal residual is not dynamic stability.",
                "Candidate order is not a statement about global optima.",
                "Geometric thickness is not a physical vortex-core radius.",
            ],
        },
    )

    print("regularisation ladder", flush=True)
    reg_rows = []
    if thi_ref:
        for ratio in REG_DELTA_OVER_THI:
            delta = ratio * thi_ref
            pair = _protocol_pair(seed_c, relaxed_c, delta=delta, r0=r0_c, correction="corrected")
            edges = edge_stats(relaxed_c)
            reg_rows.append(
                {
                    "delta_over_Thi": ratio,
                    "delta": delta,
                    "delta_over_L_T05": delta / total_length(relaxed_c),
                    "mean_edge_over_delta_T05": edges["ell_mean"] / delta,
                    "epsilon_ruban": pair["ruban"]["epsilon_perp"],
                    "epsilon_T05": pair["T05_full"]["epsilon_perp"],
                    "R_hydro": pair["R_hydro_T05_over_Ruban"],
                }
            )
    quad_rows = []
    for n in (128, 256, 512):
        sampled = equidistribute(seed, n) if n != len(seed) else seed
        # Keep the catalog seed at its native 512; other N are quadrature samples.
        if n == len(seed):
            sampled = seed
        quad_rows.append(
            {
                "N": n,
                "kind": "catalog_geometry" if n == len(seed) else "arclength_resample_of_analytic_seed",
                "not_an_independent_relaxation": n != len(seed),
                **_eps(sampled, DELTA0, R0_REF, "corrected"),
            }
        )
    jdump(
        hydro / "regularisation_sensitivity.json",
        {
            "ladder_on_protocol_C_curves": reg_rows,
            "quadrature_on_analytic_seed": quad_rows,
            "distinctions": {
                "shape_convergence": "not claimed; T05 was not re-relaxed at new N",
                "quadrature": "N=128 and N=256 are resamples of the analytic seed",
                "kernel_regularisation": "delta/Thi ladder",
                "physical_core": "not identified with Thi_p or r0",
            },
        },
    )
    backend = _gpu_lane()
    jdump(hydro / "backend_validation.json", backend)

    def _scale_status(table: dict) -> str:
        ok = (
            table["corrected_max_Ev"] <= EV_POINTWISE_MAX
            and table["corrected_max_eps_abs"] <= EPS_PERP_SCALE_ABS_MAX
            and table["corrected_max_energy_rel"] <= ENERGY_SCALE_REL_MAX
            and table["corrected_max_impulse_rel"] <= IMPULSE_SCALE_REL_MAX
            and table["corrected_max_rop_rel"] <= ROP_SCALE_REL_MAX
        )
        return GATE_PASS if ok else GATE_FAIL

    gates = [
        make_gate(
            gate_id="G25",
            description="Historical hydro scale failure reproduced",
            scientific_status=GATE_PASS if max_rel >= 0.05 else GATE_FAIL,
            execution_state=EXEC_EXECUTED,
            hypothesis="H-SCALE",
            metric="max |s mean|v_s| - mean|v_1|| / mean|v_1| on the legacy velocity",
            measured=max_rel,
            threshold=0.05,
            threshold_source="legacy failure is reproduced when the deviation is at least 5 percent",
            reason="PASS here means the historical failure was reproduced, not that scale covariance holds.",
        ),
        make_gate(
            gate_id="G26",
            description="Corrected pointwise scale covariance",
            scientific_status=(
                GATE_PASS
                if _scale_status(seed_table) == GATE_PASS and _scale_status(t05_table) == GATE_PASS
                else GATE_FAIL
            ),
            execution_state=EXEC_EXECUTED,
            hypothesis="H-SCALE",
            measured={
                "analytic_seed_max_Ev": seed_table["corrected_max_Ev"],
                "T05_max_Ev": t05_table["corrected_max_Ev"],
                "analytic_seed_max_eps_abs": seed_table["corrected_max_eps_abs"],
                "T05_max_eps_abs": t05_table["corrected_max_eps_abs"],
                "analytic_seed_status": _scale_status(seed_table),
                "T05_status": _scale_status(t05_table),
            },
            threshold={"E_v": EV_POINTWISE_MAX, "epsilon_abs": EPS_PERP_SCALE_ABS_MAX},
            threshold_source="v0.3.1 frozen software regression thresholds",
        ),
        make_gate(
            gate_id="G27",
            description="Projected normal-fit validation",
            scientific_status=GATE_PASS if fit_validation["all_ok"] else GATE_FAIL,
            execution_state=EXEC_EXECUTED,
            measured={"all_ok": fit_validation["all_ok"]},
            evidence_paths=[str(hydro / "projected_normal_fit_validation.json")],
        ),
        make_gate(
            gate_id="G28",
            description="Matched-length normal-residual comparison",
            scientific_status=GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED if protocol_b.get("R_hydro_T05_over_Ruban") is not None else EXEC_NOT,
            hypothesis="H-HYDRO",
            measured=protocol_b.get("R_hydro_T05_over_Ruban"),
            reason="Ratio measured. No Canon threshold promotes this comparison to PASS.",
        ),
        make_gate(
            gate_id="G29",
            description="Matched-thickness normal-residual comparison",
            scientific_status=GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED if isinstance(protocol_c, dict) and protocol_c.get("R_hydro_T05_over_Ruban") is not None else EXEC_NOT,
            hypothesis="H-HYDRO",
            measured=None if not isinstance(protocol_c, dict) else protocol_c.get("R_hydro_T05_over_Ruban"),
            reason="Uses measured Thi_p. a_target is not the thickness. No Canon threshold promotes the ratio to PASS.",
        ),
        make_gate(
            gate_id="G30",
            description="Regularisation sensitivity executed",
            scientific_status=(
                GATE_PASS
                if reg_rows and all(r.get("R_hydro") is not None for r in reg_rows)
                else GATE_FAIL
                if reg_rows
                else GATE_BLOCKED
            ),
            execution_state=EXEC_EXECUTED if reg_rows else EXEC_NOT,
            measured={"n_ratios": len(reg_rows), "ratios": [r["R_hydro"] for r in reg_rows]},
        ),
        make_gate(
            gate_id="G31",
            description="Reference Python backend",
            scientific_status=GATE_PASS,
            execution_state=EXEC_EXECUTED,
            measured="numpy/scipy float64",
        ),
        make_gate(
            gate_id="G32",
            description="GPU backend",
            scientific_status=GATE_BLOCKED,
            execution_state=EXEC_NOT,
            reason=backend["gpu_intel_arc"]["reason"],
        ),
    ]
    # G28/G29 PASS only means measured, which is slightly misleading next to Canon PASS.
    # Keep them as EXECUTED measurements and set scientific status from whether the
    # comparison exists, with the ratio stored. The hypothesis file interprets order.
    jdump(hydro / "hydro_gates.json", {"gates": gates})
    print(
        "legacy max rel",
        max_rel,
        "corrected Ev seed",
        seed_table["corrected_max_Ev"],
        "Ev T05",
        t05_table["corrected_max_Ev"],
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
