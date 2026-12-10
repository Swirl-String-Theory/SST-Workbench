"""Hydrodynamics on fixed geometry. Independent of the EqMultiplier patch."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from ruban_cert_v020.filament import GAMMA, LAMBDA
from ruban_cert_v020.geometry import parse_vect_points, total_length
from ruban_research_v031.projected_fit import projected_normal_fit

from .constants import (
    A_TARGET,
    EXEC_EXECUTED,
    EXEC_NOT_EXECUTED,
    GATE_FAIL,
    GATE_PASS,
    GATE_UNRESOLVED,
    HYDRO_DELTA_OVER_THI,
    HYDRO_EPS_ABS_ERR_MAX,
    HYDRO_EPS_REL_ERR_MAX,
    HYDRO_EV_SCALE_MAX,
    HYDRO_NE_LADDER,
    HYDRO_PRIMARY_DELTA_RATIO,
    HYDRO_QUAD_ORDERS,
    HYDRO_VQ_REL_ERR_MAX,
    HYDRO_WALL_CLOCK_BUDGET_S,
    LIA_R0_ABSOLUTE,
    LIA_R0_CONVENTION,
)
from .full_thickness import measure_full_thickness
from .hydro_kernel import (
    analytic_segment_velocity,
    double_count_report,
    gauss_legendre_segment,
    polygon_velocity,
    scale_pair_error,
    segment_quadrature_report,
)
from .paths import OUT, SEED_XYZ, T05_FULL_THICKNESS_LOG, T05_FULL_VECT
from .records import jdump, make_gate


def _load_xyz(path: Path) -> np.ndarray:
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        try:
            rows.append([float(parts[0]), float(parts[1]), float(parts[2])])
        except ValueError:
            continue
    if len(rows) < 4:
        raise RuntimeError(f"no curve in {path}")
    return np.asarray(rows, dtype=np.float64)


def _eps(pts: np.ndarray, delta: float, r0: float) -> float | None:
    vel = polygon_velocity(pts, delta=delta, lam=LAMBDA, r0=r0, gamma=GAMMA, correction="corrected")
    fit = projected_normal_fit(pts, vel["H_COMBINED"])
    value = fit.get("epsilon_perp")
    return None if value is None else float(value)


def _curve_quadrature(pts: np.ndarray, delta: float) -> dict:
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    edges = np.roll(p, -1, axis=0) - p
    sample = np.linspace(0, n - 1, num=min(6, n), dtype=int)
    rows = []
    worst = 0.0
    for i in sample:
        exact = analytic_segment_velocity(p, edges, p[int(i)], delta).sum(axis=0)
        en = float(np.linalg.norm(exact))
        for order in HYDRO_QUAD_ORDERS:
            acc = np.zeros(3)
            for j in range(n):
                acc += gauss_legendre_segment(p[j], edges[j], p[int(i)], delta, int(order))[0]
            rel = float(np.linalg.norm(acc - exact)) / en if en > 1e-30 else float(np.linalg.norm(acc - exact))
            worst = max(worst, rel)
            rows.append({"vertex": int(i), "Ng": int(order), "rel_err": rel})
    return {
        "Nq_sample_vertices": int(len(sample)),
        "Ne": int(n),
        "Ng": list(HYDRO_QUAD_ORDERS),
        "max_rel_err": worst,
        "threshold": HYDRO_VQ_REL_ERR_MAX,
        "pass": bool(worst <= HYDRO_VQ_REL_ERR_MAX),
        "rows_head": rows[:12],
    }


def main() -> int:
    t0 = time.perf_counter()
    hydro = OUT / "hydrodynamics"
    segment = segment_quadrature_report()
    jdump(hydro / "segment_quadrature.json", segment)
    print(f"segment quadrature pass={segment['pass']} max_rel={segment['max_rel_err_at_highest_Ng']}", flush=True)

    ruban = _load_xyz(SEED_XYZ)
    t05 = parse_vect_points(T05_FULL_VECT)
    thi_r = measure_full_thickness(ruban)
    thi_t = measure_full_thickness(t05, native_logfile=T05_FULL_THICKNESS_LOG)
    jdump(OUT / "audit" / "full_thickness.json", {"ruban": thi_r, "T05_full": thi_t})
    print(f"Thi ruban={thi_r.get('Thi_full')} T05={thi_t.get('Thi_full')}", flush=True)

    # Scale covariance on the stored Ruban polygon. R0 scales; legacy holds R0 fixed.
    scale_rows = [scale_pair_error(ruban, delta=0.05, lam=LAMBDA, r0=LIA_R0_ABSOLUTE, scale=s) for s in (0.5, 2.0)]
    corrected_ev = max(r["corrected_Ev"] for r in scale_rows)
    legacy_ev = max(r["legacy_Ev"] for r in scale_rows)
    scale_doc = {
        "LIA_R0_CONVENTION": LIA_R0_CONVENTION,
        "LIA_R0_ABSOLUTE": LIA_R0_ABSOLUTE,
        "rows": scale_rows,
        "summary": {"corrected_max_Ev": corrected_ev, "legacy_max_rel": legacy_ev},
        "equidistributed": False,
    }
    jdump(hydro / "scale_covariance_report.json", scale_doc)

    fields = polygon_velocity(t05, delta=0.05 * total_length(t05), lam=LAMBDA, r0=LIA_R0_ABSOLUTE, gamma=GAMMA)
    double = double_count_report(fields)
    jdump(hydro / "double_counting.json", double)

    quad = _curve_quadrature(t05, delta=0.05 * total_length(t05))
    ne_rows = []
    for ne in HYDRO_NE_LADDER:
        if int(ne) == len(t05):
            ne_rows.append({"Ne": int(ne), "execution_state": EXEC_EXECUTED, "note": "stored polygon; no equidistribution"})
        else:
            ne_rows.append({
                "Ne": int(ne),
                "execution_state": EXEC_NOT_EXECUTED,
                "scientific_status": GATE_UNRESOLVED,
                "note": "Ne change would equidistribute or split straight edges. Straight splits do not change the polygon; equidistribution is forbidden in this lane.",
            })
    jdump(hydro / "quadrature_ladder.json", {"Ng_Nq": quad, "Ne": ne_rows, "budgets_s": HYDRO_WALL_CLOCK_BUDGET_S})

    def matched(kind: str) -> dict:
        rows = []
        for ratio in HYDRO_DELTA_OVER_THI:
            if kind == "length":
                l_star = 1.0
                s_r = l_star / total_length(ruban)
                s_t = l_star / total_length(t05)
                delta = ratio * l_star
                pr, pt = ruban * s_r, t05 * s_t
                r0_r, r0_t = s_r * LIA_R0_ABSOLUTE, s_t * LIA_R0_ABSOLUTE
                thi_used = {"ruban": None, "T05": None, "note": "length match does not use Thi"}
            else:
                tr = thi_r.get("Thi_full")
                tt = thi_t.get("Thi_full")
                if tr is None or tt is None or tr <= 0 or tt <= 0:
                    return {"executed": False, "reason": "Thi_full missing; protocol C refused rather than borrowing the other curve's thickness"}
                s_r = A_TARGET / float(tr)
                s_t = A_TARGET / float(tt)
                delta = ratio * A_TARGET
                pr, pt = ruban * s_r, t05 * s_t
                r0_r, r0_t = s_r * LIA_R0_ABSOLUTE, s_t * LIA_R0_ABSOLUTE
                thi_used = {"ruban_Thi": tr, "T05_Thi": tt, "applied_cross_representation": False}
            er = _eps(pr, delta, r0_r)
            et = _eps(pt, delta, r0_t)
            rows.append({
                "delta_ratio": ratio,
                "primary": abs(ratio - HYDRO_PRIMARY_DELTA_RATIO) < 1e-15,
                "eps_ruban": er,
                "eps_T05": et,
                "ratio_T05_over_ruban": None if er in (None, 0.0) or et is None else et / er,
                "Thi_assignment": thi_used,
                "delta": delta,
                "R0_ruban": r0_r,
                "R0_T05": r0_t,
            })
        primary = next(r for r in rows if r["primary"])
        return {"kind": kind, "rows": rows, "primary": primary, "equidistributed": False}

    protocol_b = matched("length")
    protocol_c = matched("thickness")
    jdump(hydro / "matched_length_comparison.json", protocol_b)
    jdump(hydro / "matched_thickness_comparison.json", protocol_c)
    elapsed = time.perf_counter() - t0
    primary_ratio = (protocol_c.get("primary") or {}).get("ratio_T05_over_ruban")
    gates = [
        make_gate(
            gate_id="G_HYDRO_SEGMENT",
            description="Analytic segment versus Gauss-Legendre",
            scientific_status=GATE_PASS if segment["pass"] else GATE_FAIL,
            execution_state=EXEC_EXECUTED,
            threshold=segment["threshold"],
            measured=segment["max_rel_err_at_highest_Ng"],
            reason="segment formula test, started without the EqMultiplier patch",
        ),
        make_gate(
            gate_id="G_HYDRO_SCALE",
            description="Corrected filament velocity scale covariance",
            scientific_status=GATE_PASS if corrected_ev <= HYDRO_EV_SCALE_MAX else GATE_FAIL,
            execution_state=EXEC_EXECUTED,
            threshold=HYDRO_EV_SCALE_MAX,
            measured=corrected_ev,
        ),
        make_gate(
            gate_id="G_HYDRO_QUADRATURE",
            description="Fixed-geometry Gauss-Legendre versus the analytic segment sum",
            scientific_status=GATE_PASS if quad["pass"] else GATE_FAIL,
            execution_state=EXEC_EXECUTED,
            threshold=HYDRO_VQ_REL_ERR_MAX,
            measured=quad["max_rel_err"],
        ),
        make_gate(
            gate_id="G_HYDRO_PROTOCOL_C",
            description="Matched-thickness normal-residual ratio. A finite ratio is not a Canon pass.",
            scientific_status=GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED if primary_ratio is not None else EXEC_NOT_EXECUTED,
            measured=primary_ratio,
            reason="No frozen Canon threshold turns this ratio into a certification. Each curve uses its own Thi.",
        ),
    ]
    # Epsilon scale check on the unit-length Ruban curve against the 2x curve, corrected law.
    eps_ref = _eps(ruban, 0.05, LIA_R0_ABSOLUTE)
    eps_scaled = _eps(ruban * 2.0, 0.10, 2.0 * LIA_R0_ABSOLUTE)
    eps_abs = None if eps_ref is None or eps_scaled is None else abs(eps_scaled - eps_ref)
    eps_rel = None if eps_abs is None or not eps_ref else eps_abs / abs(eps_ref)
    gates.append(make_gate(
        gate_id="G_HYDRO_EPS_SCALE",
        description="Normal residual covariance under the corrected R0 convention",
        scientific_status=(
            GATE_UNRESOLVED if eps_abs is None
            else GATE_PASS if eps_abs <= HYDRO_EPS_ABS_ERR_MAX or (eps_rel is not None and eps_rel <= HYDRO_EPS_REL_ERR_MAX)
            else GATE_FAIL
        ),
        execution_state=EXEC_EXECUTED if eps_abs is not None else EXEC_NOT_EXECUTED,
        measured={"abs": eps_abs, "rel": eps_rel},
        threshold={"abs": HYDRO_EPS_ABS_ERR_MAX, "rel": HYDRO_EPS_REL_ERR_MAX},
    ))
    summary = {
        "elapsed_s": elapsed,
        "within_budget": elapsed <= HYDRO_WALL_CLOCK_BUDGET_S,
        "protocol_C_ratio": primary_ratio,
        "protocol_C_primary_delta_over_Thi": HYDRO_PRIMARY_DELTA_RATIO,
        "quadrature_pass": quad["pass"],
        "segment_pass": segment["pass"],
        "corrected_max_Ev": corrected_ev,
        "legacy_max_Ev": legacy_ev,
        "double_counting": double,
        "Ng": list(HYDRO_QUAD_ORDERS),
        "Ne_executed": len(t05),
        "Thi_ruban": thi_r.get("Thi_full"),
        "Thi_T05": thi_t.get("Thi_full"),
        "eqmult_dependency": False,
    }
    jdump(hydro / "hydro_summary.json", summary)
    jdump(hydro / "hydro_gates.json", {"gates": gates})
    print(f"protocol C ratio={primary_ratio} quadrature={quad['pass']} elapsed={elapsed:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
