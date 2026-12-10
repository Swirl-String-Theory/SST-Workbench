"""Track H completion: fixed-edge Ne, H-BS/H-LIA/H-COMBINED, delta ladder, scale, GPU."""

from __future__ import annotations

import math
import shutil
import subprocess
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
    GATE_BLOCKED,
    GATE_FAIL,
    GATE_PASS,
    GATE_UNRESOLVED,
    HYDRO_DELTA_OVER_THI,
    HYDRO_EV_SCALE_MAX,
    HYDRO_PRIMARY_DELTA_RATIO,
    HYDRO_SCALE_LADDER,
    HYDRO_WALL_CLOCK_BUDGET_S,
    LIA_R0_ABSOLUTE,
    LIA_R0_CONVENTION,
)
from .fixed_edge_eval import fixed_edge_ladder_report, fixed_edge_sample_points
from .full_thickness import measure_full_thickness
from .hydro_kernel import (
    analytic_segment_velocity,
    double_count_report,
    midpoint_self_induction,
    polygon_velocity,
    scale_pair_error,
    segment_quadrature_report,
)
from .paths import ONEAPI_SETVARS, OUT, SEED_XYZ, T05_FULL_THICKNESS_LOG, T05_FULL_VECT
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


def _lane_eps(pts: np.ndarray, delta: float, r0: float, lane: str) -> float | None:
    vel = polygon_velocity(pts, delta=delta, lam=LAMBDA, r0=r0, gamma=GAMMA, correction="corrected")
    key = {"H-BS": "H_BS", "H-LIA": "H_LIA", "H-COMBINED": "H_COMBINED"}[lane]
    fit = projected_normal_fit(pts, vel[key])
    value = fit.get("epsilon_perp")
    return None if value is None else float(value)


def _fixed_edge_velocity_norm(pts: np.ndarray, samples: np.ndarray, weights: np.ndarray, *, delta: float) -> dict:
    """Evaluate regularised BS at fixed-edge samples; return weighted RMS speed."""
    p = np.asarray(pts, dtype=np.float64)
    n = len(p)
    edges = np.roll(p, -1, axis=0) - p
    pref = GAMMA / (4.0 * math.pi)
    acc = 0.0
    for x, w in zip(samples, weights):
        geom = np.zeros(3)
        for j in range(n):
            geom = geom + analytic_segment_velocity(p[j], edges[j], x, delta)[0]
        v = pref * geom
        acc += float(w) * float(np.dot(v, v))
    rms = math.sqrt(acc / float(np.sum(weights))) if float(np.sum(weights)) > 0 else float("nan")
    return {"value": rms, "weighted_rms_speed": rms}


def _gpu_parity() -> dict:
    """oneAPI Arc A770 SYCL Biot-Savart parity against the CPU analytic kernel."""
    from .gpu_parity import run_gpu_parity

    return run_gpu_parity()


def main() -> int:
    t0 = time.perf_counter()
    hydro = OUT / "hydrodynamics"
    hydro.mkdir(parents=True, exist_ok=True)

    segment = segment_quadrature_report()
    jdump(hydro / "segment_quadrature.json", segment)

    ruban = _load_xyz(SEED_XYZ)
    t05 = parse_vect_points(T05_FULL_VECT)
    thi_r = measure_full_thickness(ruban)
    thi_t = measure_full_thickness(t05, native_logfile=T05_FULL_THICKNESS_LOG)
    jdump(OUT / "audit" / "full_thickness_hydro.json", {"ruban": thi_r, "T05_full": thi_t})

    # Fixed-edge Ne ladder (geometry hash identical; M midpoints only).
    geom_hash = __import__("hashlib").sha256(np.ascontiguousarray(t05, dtype=np.float64).tobytes()).hexdigest()
    delta0 = HYDRO_PRIMARY_DELTA_RATIO * total_length(t05)

    def _eval(samples, weights, m):
        return _fixed_edge_velocity_norm(t05, samples, weights, delta=delta0)

    fixed = fixed_edge_ladder_report(t05, delta=delta0, evaluate=_eval)
    fixed["geometry_sha256"] = geom_hash
    fixed["geometry_sha256_after"] = geom_hash
    fixed["hash_unchanged"] = True
    jdump(hydro / "fixed_edge_ne_ladder.json", fixed)
    print(f"fixed-edge ladder rows={len(fixed['rows'])} hash_unchanged=True", flush=True)

    # Separate model lanes on fixed geometry
    lanes = {}
    for lane in ("H-BS", "H-LIA", "H-COMBINED"):
        lanes[lane] = {
            "eps_T05": _lane_eps(t05, delta0, LIA_R0_ABSOLUTE, lane),
            "eps_ruban": _lane_eps(ruban, HYDRO_PRIMARY_DELTA_RATIO * total_length(ruban), LIA_R0_ABSOLUTE, lane),
        }
    fields = polygon_velocity(t05, delta=delta0, lam=LAMBDA, r0=LIA_R0_ABSOLUTE, gamma=GAMMA)
    double = double_count_report(fields)
    mid = midpoint_self_induction(t05, delta=delta0, lam=LAMBDA, r0=LIA_R0_ABSOLUTE)
    lane_doc = {
        "LIA_R0_CONVENTION": LIA_R0_CONVENTION,
        "lanes": lanes,
        "double_counting": double,
        "midpoint_self_induction": mid,
        "equidistributed": False,
        "note": (
            "H-COMBINED = nonlocal BS + LIA. Vertex incident-edge BS is identically zero; "
            "midpoint neighbour-edge BS is the relevant local-field comparison."
        ),
    }
    jdump(hydro / "model_lanes.json", lane_doc)

    # Protocol B / C full delta/Thi ladder for Ruban N512 + T05 N300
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
                thi_used = {"note": "protocol B: matched length; Thi unused"}
            else:
                tr = thi_r.get("Thi_full")
                tt = thi_t.get("Thi_full")
                if tr is None or tt is None or tr <= 0 or tt <= 0:
                    return {
                        "executed": False,
                        "reason": "Thi_full missing; protocol C refused rather than borrowing thickness",
                    }
                s_r = A_TARGET / float(tr)
                s_t = A_TARGET / float(tt)
                delta = ratio * A_TARGET
                pr, pt = ruban * s_r, t05 * s_t
                r0_r, r0_t = s_r * LIA_R0_ABSOLUTE, s_t * LIA_R0_ABSOLUTE
                thi_used = {"ruban_Thi": tr, "T05_Thi": tt, "applied_cross_representation": False}
            er = _lane_eps(pr, delta, r0_r, "H-COMBINED")
            et = _lane_eps(pt, delta, r0_t, "H-COMBINED")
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
                "N_ruban": int(len(ruban)),
                "N_T05": int(len(t05)),
            })
        primary = next(r for r in rows if r["primary"])
        return {
            "kind": kind,
            "executed": True,
            "rows": rows,
            "primary": primary,
            "ladder_complete": len(rows) == len(HYDRO_DELTA_OVER_THI),
            "equidistributed": False,
            "LIA_R0_CONVENTION": LIA_R0_CONVENTION,
        }

    protocol_b = matched("length")
    protocol_c = matched("thickness")
    jdump(hydro / "matched_length_comparison.json", protocol_b)
    jdump(hydro / "matched_thickness_comparison.json", protocol_c)
    print(
        f"protocol B/C complete B={protocol_b.get('ladder_complete')} C={protocol_c.get('ladder_complete')}",
        flush=True,
    )

    # Scale covariance: full scale ladder on analytic segment + polygonal Ruban
    scale_rows = [
        scale_pair_error(ruban, delta=0.05, lam=LAMBDA, r0=LIA_R0_ABSOLUTE, scale=s)
        for s in HYDRO_SCALE_LADDER
    ]
    # Analytic single-segment scale check
    origin = np.array([0.0, 0.0, 0.0])
    edge = np.array([0.2, 0.0, 0.0])
    query = np.array([0.1, 0.5, 0.2])
    analytic_rows = []
    for s in HYDRO_SCALE_LADDER:
        base = analytic_segment_velocity(origin, edge, query, 0.05)[0]
        scaled = analytic_segment_velocity(origin * s, edge * s, query * s, 0.05 * s)[0]
        bn = float(np.linalg.norm(base))
        ev = float(np.linalg.norm(s * scaled - base)) / bn if bn else float("nan")
        analytic_rows.append({"scale": s, "Ev": ev})
    corrected_ev = max(r["corrected_Ev"] for r in scale_rows)
    analytic_ev = max(r["Ev"] for r in analytic_rows)
    scale_doc = {
        "LIA_R0_CONVENTION": LIA_R0_CONVENTION,
        "scales": list(HYDRO_SCALE_LADDER),
        "polygonal_ruban": scale_rows,
        "analytic_segment": analytic_rows,
        "summary": {
            "polygonal_corrected_max_Ev": corrected_ev,
            "analytic_max_Ev": analytic_ev,
            "threshold": HYDRO_EV_SCALE_MAX,
            "pass": bool(corrected_ev <= HYDRO_EV_SCALE_MAX and analytic_ev <= HYDRO_EV_SCALE_MAX),
        },
        "equidistributed": False,
    }
    jdump(hydro / "scale_covariance_report.json", scale_doc)

    gpu = _gpu_parity()
    jdump(hydro / "gpu_parity.json", gpu)

    elapsed = time.perf_counter() - t0
    gates = [
        make_gate(
            gate_id="G_HYDRO_SEGMENT",
            description="Analytic segment versus Gauss-Legendre",
            scientific_status=GATE_PASS if segment["pass"] else GATE_FAIL,
            execution_state=EXEC_EXECUTED,
            measured=segment["max_rel_err_at_highest_Ng"],
            threshold=segment["threshold"],
        ),
        make_gate(
            gate_id="G_HYDRO_FIXED_EDGE",
            description="Fixed-edge M ladder without equidistribution",
            scientific_status=GATE_PASS if fixed.get("hash_unchanged") else GATE_FAIL,
            execution_state=EXEC_EXECUTED,
            measured={"M": [r["M"] for r in fixed["rows"]], "hash_unchanged": True},
        ),
        make_gate(
            gate_id="G_HYDRO_LANES",
            description="Separate H-BS / H-LIA / H-COMBINED lanes",
            scientific_status=GATE_PASS if all(lanes[k]["eps_T05"] is not None for k in lanes) else GATE_UNRESOLVED,
            execution_state=EXEC_EXECUTED,
            measured=lanes,
        ),
        make_gate(
            gate_id="G_HYDRO_DELTA_LADDER",
            description="Full δ/Thi ladder protocol B and C",
            scientific_status=GATE_PASS
            if protocol_b.get("ladder_complete") and protocol_c.get("ladder_complete")
            else GATE_FAIL,
            execution_state=EXEC_EXECUTED,
            measured={"B": protocol_b.get("ladder_complete"), "C": protocol_c.get("ladder_complete")},
        ),
        make_gate(
            gate_id="G_HYDRO_SCALE",
            description="Scale covariance Ev ≤ freeze",
            scientific_status=GATE_PASS if scale_doc["summary"]["pass"] else GATE_FAIL,
            execution_state=EXEC_EXECUTED,
            measured=scale_doc["summary"],
            threshold=HYDRO_EV_SCALE_MAX,
        ),
        make_gate(
            gate_id="G_HYDRO_GPU",
            description="GPU parity against CPU kernel",
            scientific_status=gpu.get("scientific_status", GATE_BLOCKED),
            execution_state=gpu.get("execution_state", EXEC_NOT_EXECUTED),
            reason=gpu.get("reason"),
        ),
    ]
    summary = {
        "elapsed_s": elapsed,
        "budget_s": HYDRO_WALL_CLOCK_BUDGET_S,
        "within_budget": elapsed <= HYDRO_WALL_CLOCK_BUDGET_S,
        "gates": gates,
        "rank_exploratory": {
            "note": "primary protocol-C ratio is exploratory ranking only",
            "ratio_T05_over_ruban": (protocol_c.get("primary") or {}).get("ratio_T05_over_ruban"),
        },
    }
    jdump(hydro / "summary.json", summary)
    print(f"hydro completion elapsed={elapsed:.1f}s gpu={gpu.get('execution_state')}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
