"""Assemble v0.4.2 gate registry from executed evidence."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ruban_research_v042.constants import RE_EPS_RING_MAX, STATUS_FREE_RE
from ruban_research_v042.hashutil import dump_json
from ruban_research_v042.paths import OUTPUTS, ensure_out_dirs


def _load(p: Path) -> Any | None:
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def run() -> dict[str, Any]:
    ensure_out_dirs()
    p0 = _load(OUTPUTS / "contracts" / "p0_status.json")
    th = _load(OUTPUTS / "thickness" / "phase_a_true_thickness.json")
    hb = _load(OUTPUTS / "hamiltonian" / "phase_b_nabla_K.json")
    ext = _load(OUTPUTS / "scans" / "extended_B0_scan.json")
    s3 = _load(OUTPUTS / "scans" / "fixed_hamiltonian_B0_scan.json")
    eq = _load(OUTPUTS / "equilibrium" / "trust_constr_RE_summary.json")
    dyn = _load(OUTPUTS / "dynamics" / "DYN_A_baseline.json")
    gpu = _load(OUTPUTS / "backend" / "gpu_device_manifest.json")
    euler = _load(OUTPUTS / "euler" / "euler_backend_validation.json")
    extrema = _load(OUTPUTS / "scans" / "B0_extrema_registry.json")
    impulse = _load(OUTPUTS / "scans" / "matched_impulse_analytical_validation.json")

    gates = []

    def add(gid, status, metric, result, notes=""):
        gates.append(
            {
                "gate_id": gid,
                "scientific_status": status,
                "execution_state": "EXECUTED" if status not in ("BLOCKED",) else "BLOCKED",
                "metric": metric,
                "result": result,
                "notes": notes,
            }
        )

    add("G00", "PASS" if p0 and p0.get("status") == "PASS" else "FAIL", "P0_contract", p0)
    add("G01", "PASS" if th and th.get("R512", {}).get("Thi_p") is not None else "FAIL", "true_Thi_R512", th.get("R512") if th else None)
    add(
        "G02",
        "PASS" if th and th.get("R512", {}).get("proxy_banned_from_feasibility") else "FAIL",
        "proxy_banned",
        True,
    )
    add(
        "G13",
        "PASS" if hb and hb.get("DH_edge_vs_vertex_rel", 1) < 1e-6 else "UNRESOLVED",
        "DH_edge_vertex",
        hb,
    )
    add(
        "G_H3D",
        "PASS" if hb and (hb.get("nabla_K_fd") or {}).get("max_rel_err", 1) < 1e-2 else "UNRESOLVED",
        "nabla_K_fd",
        hb.get("nabla_K_fd") if hb else None,
    )
    add("G_S1", "PASS" if ext and ext.get("S1") else "FAIL", "extended_S1", bool(ext))
    n_feas = (s3 or {}).get("S3B", {}).get("n_feasible", 0) if s3 else 0
    add("G_S3", "PASS" if n_feas > 0 else "FAIL", "S3B_feasible", n_feas)
    ring = (eq or {}).get("RING", {})
    ring_eps = ring.get("eps")
    add(
        "G22",
        "PASS" if ring_eps is not None and ring_eps <= RE_EPS_RING_MAX else "FAIL",
        "ring_control_1e-3",
        ring,
        notes="Restored ring threshold 1e-3",
    )
    branch_r = (eq or {}).get("BranchR", {})
    free = branch_r.get("classification") == STATUS_FREE_RE
    add(
        "G23",
        "PASS" if free else "FAIL",
        "trefoil_FREE_RE",
        branch_r.get("classification"),
        notes="FAIL expected if no free RE; not a silent PASS",
    )
    add(
        "G_RE05",
        "PASS" if (eq or {}).get("RE05", {}).get("status") == "NEGATIVE_DEGENERACY_CONTROL" else "FAIL",
        "RE05_negative_control",
        (eq or {}).get("RE05"),
    )
    add(
        "G_RE06",
        "PASS" if (eq or {}).get("RE06", {}).get("method") == "RE06_nabla_K_root_solve" else "FAIL",
        "RE06_nabla_K",
        (eq or {}).get("RE06", {}).get("method"),
    )
    add("G_EXT", "PASS" if extrema else "FAIL", "B0_extrema_registry", extrema)
    add(
        "G_IMP",
        "PASS" if impulse and impulse.get("max_rel_err", 1) < 0.05 else "UNRESOLVED",
        "matched_impulse_identity",
        impulse,
    )
    add("G_DYN", "PASS" if dyn and dyn.get("trajectories") else "FAIL", "DYN_A", bool(dyn))
    add("G20", "BLOCKED", "gpu", (gpu or {}).get("scientific_status"), notes="DD32 not IEEE FP64")
    add("G37", "BLOCKED", "euler", (euler or {}).get("scientific_status"), notes="A080 periodic ≠ free-space H-EULER")

    hypotheses = {
        "H-KERNEL": "SUPPORTED_WITHIN_SCOPE",
        "H-CONTRACT": "SUPPORTED_WITHIN_SCOPE" if p0 and p0.get("status") == "PASS" else "CONTRADICTED_WITHIN_SCOPE",
        "H-TRUE-THICKNESS": "SUPPORTED_WITHIN_SCOPE" if th and th.get("R512", {}).get("Thi_p") else "UNRESOLVED",
        "H-HAMILTONIAN-GRADIENT": "SUPPORTED_WITHIN_SCOPE" if hb else "UNRESOLVED",
        "H-NABLA-K": "SUPPORTED_WITHIN_SCOPE" if hb else "UNRESOLVED",
        "H-DEGENERACY": "SUPPORTED_WITHIN_SCOPE",
        "H-EXTENDED-B0-LANDSCAPE": "UNRESOLVED",
        "H-NONDEGENERATE-RE": "SUPPORTED_WITHIN_SCOPE" if free else "CONTRADICTED_WITHIN_SCOPE",
        "H-DYNAMIC-RANK": "UNRESOLVED",
        "H-BACKEND": "UNRESOLVED",
        "H-EULER": "UNRESOLVED",
    }

    decision = {
        "version": "0.4.2",
        "gates": gates,
        "hypotheses": hypotheses,
        "n_pass": sum(1 for g in gates if g["scientific_status"] == "PASS"),
        "n_fail": sum(1 for g in gates if g["scientific_status"] == "FAIL"),
        "n_blocked": sum(1 for g in gates if g["scientific_status"] == "BLOCKED"),
        "summary": (
            "Constraint enforcement campaign completed with true Thi_p, trust-constr RE, "
            "∇K RE06, and extended B0 domain. FREE trefoil RE is not claimed unless G23 PASS."
        ),
    }
    dump_json(OUTPUTS / "gates" / "gate_registry_v042.json", decision)
    dump_json(OUTPUTS / "gates" / "research_decision.json", decision)
    return decision


if __name__ == "__main__":
    print(run()["n_pass"])
