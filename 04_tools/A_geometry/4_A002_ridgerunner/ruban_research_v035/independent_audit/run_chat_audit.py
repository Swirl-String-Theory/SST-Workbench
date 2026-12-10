"""Execute independent chat-audit regressions (Protocol B/C pure Biot–Savart)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from ruban_research_v035.constants import (
    CHAT_AUDIT_EPS_ABS_TOL,
    CLAIM_DISCREPANCY,
    CLAIM_RECOMPUTED,
    GAMMA_CHAT_AUDIT,
    PROTOCOL_B_EPS,
    PROTOCOL_B_M16_RATIO,
    PROTOCOL_C_EPS,
    PROTOCOL_C_M64_RATIO,
    PROTOCOL_DELTA_OVER_L,
    PROTOCOL_DELTA_OVER_THI,
)
from ruban_research_v035.hashutil import dump_json
from ruban_research_v035.history.claim_registry import update_claim_coverage
from ruban_research_v035.history.seed_analytic import sample_polygon
from ruban_research_v035.independent_audit.biot_savart_reference import (
    fixed_edge_samples,
    polygon_bs_velocity,
    scale_to_length,
    scale_to_thickness,
    validate_analytic_vs_quadrature,
)
from ruban_research_v035.independent_audit.projected_fit_reference import projected_normal_residual
from ruban_research_v035.paths import IMMUTABLE_INPUTS, OUTPUTS, V030, V031, ensure_out_dirs


def _load_vect(path: Path) -> np.ndarray:
    # Prefer numpy load of XYZ-like; VECT via simple parser.
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".xyz":
        pts = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) >= 3:
                pts.append([float(parts[0]), float(parts[1]), float(parts[2])])
        return np.asarray(pts, dtype=np.float64)
    # VECT: after "VECT" header find float triples.
    pts = []
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) == 3:
            try:
                pts.append([float(parts[0]), float(parts[1]), float(parts[2])])
            except ValueError:
                continue
    if len(pts) < 4:
        raise FileNotFoundError(f"could not parse VECT vertices from {path}")
    return np.asarray(pts, dtype=np.float64)


def _resolve_t05() -> np.ndarray:
    cand = list((V030 / "experiments" / "T05" / "full").rglob("*.final.vect"))
    if not cand:
        # Fallback: copy under immutable if present
        alt = IMMUTABLE_INPUTS / "T05" / "geom_t05.final.vect"
        if alt.is_file():
            return _load_vect(alt)
        raise FileNotFoundError("T05 final.vect not found")
    return _load_vect(cand[-1])


def _thickness_full(pts: np.ndarray) -> float:
    try:
        from ruban_research_v034.full_thickness import method_b_thickness

        return float(method_b_thickness(pts)["Thi_full"])
    except Exception:
        # Independent crude proxy only if full method unavailable
        from ruban_research_v035.independent_audit.biot_savart_reference import polygonal_thickness_proxy

        return float(polygonal_thickness_proxy(pts))


def epsilon_for_geometry(pts: np.ndarray, m: int, delta: float) -> dict[str, Any]:
    samples, weights, tangents = fixed_edge_samples(pts, m)
    # Chunked evaluation to avoid huge tensors
    chunk = 512
    vel = np.zeros_like(samples)
    for i0 in range(0, len(samples), chunk):
        i1 = min(len(samples), i0 + chunk)
        vel[i0:i1] = polygon_bs_velocity(pts, samples[i0:i1], delta, gamma=GAMMA_CHAT_AUDIT)
    fit = projected_normal_residual(samples, vel, tangents, weights)
    return {
        "M": m,
        "Ne": len(samples),
        "delta": delta,
        "epsilon": fit["relative_normal_residual"],
        "absolute_normal_rms": fit["absolute_normal_rms_velocity"],
        "min_Q": fit["min_Q"],
        "denominator": fit["denominator"],
        "rank": fit["matrix_rank"],
    }


def protocol_ladder(
    ruban: np.ndarray,
    t05: np.ndarray,
    *,
    mode: str,
) -> dict[str, Any]:
    if mode == "B":
        L_ref = float(np.sum(np.linalg.norm(np.roll(ruban, -1, axis=0) - ruban, axis=1)))
        r = scale_to_length(ruban, L_ref)
        t = scale_to_length(t05, L_ref)
        delta = PROTOCOL_DELTA_OVER_L * L_ref
        targets = PROTOCOL_B_EPS
        ms = sorted(targets)
    else:
        thi_r = _thickness_full(ruban)
        thi_t = _thickness_full(t05)
        thi_ref = thi_r
        r = scale_to_thickness(ruban, thi_ref, thi_r)
        t = scale_to_thickness(t05, thi_ref, thi_t)
        delta = PROTOCOL_DELTA_OVER_THI * thi_ref
        targets = PROTOCOL_C_EPS
        ms = sorted(targets)

    rows = []
    for m in ms:
        er = epsilon_for_geometry(r, m, delta)
        et = epsilon_for_geometry(t, m, delta)
        tr = targets[m]
        rows.append(
            {
                "M": m,
                "ruban_eps": er["epsilon"],
                "t05_eps": et["epsilon"],
                "ruban_target": tr["ruban"],
                "t05_target": tr["t05"],
                "ruban_abs_err": abs(er["epsilon"] - tr["ruban"]),
                "t05_abs_err": abs(et["epsilon"] - tr["t05"]),
                "ruban_match": abs(er["epsilon"] - tr["ruban"]) <= CHAT_AUDIT_EPS_ABS_TOL,
                "t05_match": abs(et["epsilon"] - tr["t05"]) <= CHAT_AUDIT_EPS_ABS_TOL,
                "ruban_abs_rms": er["absolute_normal_rms"],
                "t05_abs_rms": et["absolute_normal_rms"],
                "Ne_ruban": er["Ne"],
                "Ne_t05": et["Ne"],
            }
        )
    ratio = None
    if mode == "B" and rows:
        last = rows[-1]
        ratio = last["t05_eps"] / last["ruban_eps"] if last["ruban_eps"] else None
    if mode == "C" and rows:
        last = rows[-1]
        ratio = last["t05_eps"] / last["ruban_eps"] if last["ruban_eps"] else None
    return {
        "mode": mode,
        "delta": delta,
        "rows": rows,
        "ratio": ratio,
        "ratio_target": PROTOCOL_B_M16_RATIO if mode == "B" else PROTOCOL_C_M64_RATIO,
    }


def run() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    seg = validate_analytic_vs_quadrature()
    ruban = sample_polygon()
    t05 = _resolve_t05()
    # Cache copies into immutable inputs
    np.save(IMMUTABLE_INPUTS / "analytic_ruban" / "ruban_n512.npy", ruban)
    (IMMUTABLE_INPUTS / "T05").mkdir(parents=True, exist_ok=True)
    np.save(IMMUTABLE_INPUTS / "T05" / "t05_pts.npy", t05)

    proto_b = protocol_ladder(ruban, t05, mode="B")
    proto_c = protocol_ladder(ruban, t05, mode="C")
    report = {
        "segment_validation": seg,
        "protocol_B": proto_b,
        "protocol_C": proto_c,
        "gamma": GAMMA_CHAT_AUDIT,
        "lane": "pure_regularised_biot_savart",
        "elapsed_s": time.perf_counter() - t0,
        "policy": "Historical ChatGPT targets are untrusted; discrepancies retained.",
    }
    out = OUTPUTS / "independent_audit"
    dump_json(out / "independent_chat_audit.json", report)
    dump_json(out / "independent_biot_savart_regression.json", {"segment": seg, "protocol_B": proto_b, "protocol_C": proto_c})
    dump_json(
        out / "fixed_edge_normal_residual_convergence.json",
        {"protocol_B_rows": proto_b["rows"], "protocol_C_rows": proto_c["rows"]},
    )

    def _cov(rows: list[dict[str, Any]]) -> str:
        ok = all(r["ruban_match"] and r["t05_match"] for r in rows)
        return CLAIM_RECOMPUTED if ok else CLAIM_DISCREPANCY

    update_claim_coverage("BS_SEGMENT", CLAIM_RECOMPUTED if seg["ok"] else CLAIM_DISCREPANCY, evidence=[str(out / "independent_biot_savart_regression.json")])
    update_claim_coverage("BS_PROTO_B", _cov(proto_b["rows"]), evidence=[str(out / "independent_chat_audit.json")])
    update_claim_coverage("BS_PROTO_C", _cov(proto_c["rows"]), evidence=[str(out / "independent_chat_audit.json")])
    update_claim_coverage("BS_PROJ_FIT", CLAIM_RECOMPUTED, evidence=[str(out / "fixed_edge_normal_residual_convergence.json")])
    return report


def main() -> int:
    r = run()
    print(json.dumps({"elapsed_s": r["elapsed_s"], "seg_ok": r["segment_validation"]["ok"], "B_ratio": r["protocol_B"]["ratio"], "C_ratio": r["protocol_C"]["ratio"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
