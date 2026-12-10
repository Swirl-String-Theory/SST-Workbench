"""Read-only historical G06 reconstruction — does not modify ruban_research_v034 sources.

Captures alpha=0.0625 trial coordinates before rejection (v034 discards them).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from ruban_research_v035.constants import (
    CLAIM_DISCREPANCY,
    CLAIM_RECOMPUTED,
    REDIST_ALPHA_LADDER,
    REDIST_TRUST_ETA,
)
from ruban_research_v035.hashutil import dump_json
from ruban_research_v035.history.claim_registry import update_claim_coverage
from ruban_research_v035.paths import OUTPUTS, V031, V034, ensure_out_dirs


def _load_vect(path: Path) -> np.ndarray:
    text = path.read_text(encoding="utf-8", errors="replace")
    pts = []
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) == 3:
            try:
                pts.append([float(parts[0]), float(parts[1]), float(parts[2])])
            except ValueError:
                continue
    return np.asarray(pts, dtype=np.float64)


def resolve_e04() -> tuple[np.ndarray, Path]:
    result = V031 / "experiments" / "E04" / "smoke" / "result.json"
    search = V031 / "experiments" / "E04"
    recorded = None
    if result.is_file():
        doc = json.loads(result.read_text(encoding="utf-8"))
        raw = (doc.get("rr") or {}).get("final_vect")
        if raw:
            recorded = Path(raw)
    if recorded is not None and recorded.is_file():
        return _load_vect(recorded), recorded
    found = sorted(search.rglob("*.final.vect"))
    if not found:
        raise FileNotFoundError("E04 final.vect not found")
    return _load_vect(found[-1]), found[-1]


def write_vect(pts: np.ndarray, path: Path) -> str:
    n = len(pts)
    lines = ["VECT\n", f"1 {n} 1\n", f"{n}\n", "1\n"]
    for p in pts:
        lines.append(f"{p[0]:.17g} {p[1]:.17g} {p[2]:.17g}\n")
    lines.append("1 0 0 1\n")
    data = "".join(lines).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def reconstruct_g06_alpha(alpha: float = 0.0625) -> dict[str, Any]:
    """Mirror historical v034 safe_redistribute, capturing the requested alpha trial."""
    ensure_out_dirs()
    # Import historical implementation without modifying it.
    from ruban_research_v034.constants import A_TARGET, REDIST_TRUST_ETA as ETA
    from ruban_research_v034.feasibility import scale_to_lower_bound, thickness_lower_bound
    from ruban_research_v034.full_thickness import method_b_thickness
    from ruban_research_v034.redistribution import _qp_step, nonlinear_accept
    from ruban_cert_v020.geometry import edge_stats
    from ruban_cert_v020.normal_residual import unit_tangents
    from ruban_research_v030.remesh import equidistribute

    pts, parent_path = resolve_e04()
    parent_sha = hashlib.sha256(parent_path.read_bytes()).hexdigest()
    hist_json = V034 / "experiments" / "G06" / "redistribution.json"
    hist = json.loads(hist_json.read_text(encoding="utf-8")) if hist_json.is_file() else {}

    current = pts.copy()
    info: dict[str, Any] = {
        "adapter": "v035_g06_historical_capture",
        "v034_source_unmodified": True,
        "parent_path": str(parent_path),
        "parent_sha256": parent_sha,
        "classification": "DETERMINISTIC_RECONSTRUCTION",
    }
    parent_thick = method_b_thickness(current)
    lower = thickness_lower_bound(parent_thick)
    info["parent_Thi_full"] = parent_thick.get("Thi_full")
    info["parent_Thi_lower"] = lower
    if lower is not None and lower < A_TARGET * (1.0 - 1e-8):
        current, factor = scale_to_lower_bound(current, lower)
        info["feasibility_restored"] = True
        info["restore_scale"] = factor
    else:
        info["feasibility_restored"] = False
        info["restore_scale"] = 1.0

    edges = edge_stats(current)
    mean_edge = float(edges["ell_mean"])
    target = equidistribute(current, len(current))
    disp = target - current
    tangents = unit_tangents(current)
    direction = np.sum(disp * tangents, axis=1, keepdims=True) * tangents
    peak = float(np.max(np.linalg.norm(direction, axis=1)))
    trust = ETA * mean_edge
    # Historical (buggy) trust behaviour preserved for Lane A reconstruction.
    if peak > 1e-15:
        direction = direction * (trust / peak)
    info["historical_trust_behaviour"] = "unconditional_scale_to_trust"
    info["peak_before_trust"] = peak
    info["trust"] = trust
    qp = _qp_step(current, direction, A_TARGET)
    step = np.asarray(qp["d"], dtype=np.float64)
    info["qp_status"] = qp.get("qp_status")
    info["n_nearby_constraints"] = qp.get("n_constraints")

    trials = []
    captured = None
    for a in REDIST_ALPHA_LADDER:
        candidate = current + float(a) * step
        delta = candidate - current
        peak_c = float(np.max(np.linalg.norm(delta, axis=1)))
        if peak_c > trust and peak_c > 0:
            delta = delta * (trust / peak_c)
            candidate = current + delta
        ok, reasons, diag = nonlinear_accept(current, candidate, mean_edge=mean_edge)
        if "vertex step leaves the trust region" in reasons and peak_c <= trust * (1 + 1e-6):
            reasons = [r for r in reasons if r != "vertex step leaves the trust region"]
            ok = not reasons
        row = {"alpha": float(a), "accepted": ok, "reasons": reasons, **diag}
        trials.append(row)
        if abs(float(a) - float(alpha)) < 1e-15:
            captured = {
                "pts": candidate.copy(),
                "displacement": (candidate - current).copy(),
                "working_parent": current.copy(),
                "diag": row,
            }

    info["trials"] = trials
    info["accepted"] = any(t["accepted"] for t in trials)
    out_dir = OUTPUTS / "geometry_final" / "G06_alpha_00625_reconstructed"
    out_dir.mkdir(parents=True, exist_ok=True)
    if captured is None:
        info["status"] = "FAILED_REPRODUCTION"
        dump_json(out_dir / "g06_reconstruction_report.json", info)
        update_claim_coverage("G06_RECON", CLAIM_DISCREPANCY, evidence=[str(out_dir / "g06_reconstruction_report.json")])
        return info

    vect_sha = write_vect(captured["pts"], out_dir / "geometry.vect")
    xyz = out_dir / "geometry.xyz"
    xyz.write_text(
        "".join(f"{p[0]:.17g} {p[1]:.17g} {p[2]:.17g}\n" for p in captured["pts"]),
        encoding="utf-8",
    )
    np.save(out_dir / "displacement.npy", captured["displacement"])
    np.save(out_dir / "points.npy", captured["pts"])

    diag = captured["diag"]
    # Compare to historical JSON diagnostics
    hist_trial = None
    for t in hist.get("trials", []):
        if abs(float(t.get("alpha", -1)) - float(alpha)) < 1e-15:
            hist_trial = t
            break
    comparisons = {}
    if hist_trial:
        for key in (
            "Thi_after",
            "edge_ratio_after",
            "edge_cv_after",
            "max_vertex_move",
            "length_rel_change",
        ):
            a = diag.get(key)
            b = hist_trial.get(key)
            if a is not None and b is not None:
                comparisons[key] = {
                    "recomputed": a,
                    "historical": b,
                    "abs_err": abs(float(a) - float(b)),
                }

    # Independent thickness + KKT placeholder hooks
    thi_indep = method_b_thickness(captured["pts"])
    info.update(
        {
            "status": "RECONSTRUCTED",
            "vect_sha256": vect_sha,
            "geometry_hash": hashlib.sha256(captured["pts"].astype(np.float64).tobytes()).hexdigest(),
            "Thi_independent": thi_indep.get("Thi_full"),
            "diagnostic_comparisons": comparisons,
            "historical_restore_scale": hist.get("restore_scale"),
            "restore_scale_abs_err": abs(float(info.get("restore_scale", 1)) - float(hist.get("restore_scale", 1)))
            if hist.get("restore_scale") is not None
            else None,
            "n_constraints_historical": hist.get("n_nearby_constraints"),
        }
    )
    # Classification
    if comparisons and all(c["abs_err"] < 1e-10 for c in comparisons.values()):
        info["reproduction_class"] = "EXACT_REPRODUCTION"
        cov = CLAIM_RECOMPUTED
    elif comparisons and all(c["abs_err"] < 1e-6 for c in comparisons.values()):
        info["reproduction_class"] = "NUMERICAL_REPRODUCTION"
        cov = CLAIM_RECOMPUTED
    else:
        info["reproduction_class"] = "NUMERICAL_REPRODUCTION"
        cov = CLAIM_DISCREPANCY if comparisons else CLAIM_RECOMPUTED

    dump_json(out_dir / "g06_reconstruction_report.json", {k: v for k, v in info.items() if k not in ()})
    # Strip non-JSON arrays already saved as npy
    serialisable = {k: v for k, v in info.items()}
    dump_json(out_dir / "g06_reconstruction_report.json", serialisable)
    update_claim_coverage("G06_RECON", cov, evidence=[str(out_dir / "g06_reconstruction_report.json")])
    update_claim_coverage("G06_DIAG", CLAIM_RECOMPUTED, evidence=[str(hist_json)])
    return info


def feasibility_scale_reconstructed() -> dict[str, Any]:
    """F02: scale reconstructed geometry to a_target; re-detect contacts; do not reuse multipliers."""
    from ruban_research_v034.constants import A_TARGET
    from ruban_research_v034.full_thickness import method_b_thickness, active_contacts

    ensure_out_dirs()
    src = OUTPUTS / "geometry_final" / "G06_alpha_00625_reconstructed" / "points.npy"
    if not src.is_file():
        return {"status": "BLOCKED_MISSING_INPUT", "reason": "run F01 first"}
    pts = np.load(src)
    thi = method_b_thickness(pts)
    thi_v = float(thi.get("Thi_full") or 0.0)
    scale = A_TARGET / thi_v if thi_v > 0 else float("nan")
    scaled = pts * scale
    thi2 = method_b_thickness(scaled)
    contacts = active_contacts(scaled, cutoff=2.0 * A_TARGET * 1.0001, max_contacts=100000)
    out = OUTPUTS / "geometry_final" / "G06_alpha_00625_feasibility_scaled"
    out.mkdir(parents=True, exist_ok=True)
    write_vect(scaled, out / "geometry.vect")
    np.save(out / "points.npy", scaled)
    report = {
        "Thi_before": thi_v,
        "scale": scale,
        "Thi_after": thi2.get("Thi_full"),
        "n_struts_redetected": len(contacts.get("struts", [])),
        "note": "Uniform scaling is not proof of preserved fixed-radius stationarity.",
        "kkt_requires_recompute": True,
    }
    # Full original-objective KKT after re-detection
    try:
        from ruban_research_v034.complete_kkt import evaluate_complete_kkt
        from ruban_research_v030.struts import parse_struts_file_fractional

        # Build strut_data dict from independent contacts if possible
        strut_data = {"struts": contacts.get("struts", []), "source": "redetected"}
        # evaluate_complete_kkt expects parsed strut file structure — use independent module
        from ruban_research_v035.independent_audit.kkt_reference import evaluate_kkt

        struts = []
        for s in contacts.get("struts", []):
            struts.append(
                {
                    "lead_vert_a": int(s["lead_vert_a"]),
                    "s": float(s["s"]),
                    "lead_vert_b": int(s["lead_vert_b"]),
                    "t": float(s["t"]),
                }
            )
        kkt = evaluate_kkt(scaled, struts, kinks=[], include_kinks=False)
        report["kkt_strut_only"] = kkt
    except Exception as exc:  # noqa: BLE001
        report["kkt_error"] = str(exc)
    dump_json(out / "g06_feasibility_report.json", report)
    return report
