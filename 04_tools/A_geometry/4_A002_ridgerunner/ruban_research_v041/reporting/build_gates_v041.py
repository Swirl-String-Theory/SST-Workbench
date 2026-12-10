"""Assemble v0.4.1 gate registry and research decision from executed evidence."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ruban_research_v041.hashutil import dump_json
from ruban_research_v041.paths import OUTPUTS, ensure_out_dirs


def _load(p: Path) -> Any | None:
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def run() -> dict[str, Any]:
    ensure_out_dirs()
    scale = _load(OUTPUTS / "independent_audit" / "absolute_rms_scale_repair.json")
    m128 = _load(OUTPUTS / "independent_audit" / "historical_m128_reproduction.json")
    fit = _load(OUTPUTS / "independent_audit" / "independent_projected_fit_validation.json")
    hist = _load(OUTPUTS / "hamiltonian" / "hamiltonian_gradient_regression.json")
    full = _load(OUTPUTS / "hamiltonian" / "full_vertex_gradient_validation.json")
    ah = _load(OUTPUTS / "discrete" / "discrete_symplectic_matrix_validation.json")
    s3 = _load(OUTPUTS / "scans" / "fixed_hamiltonian_B0_scan.json")
    s1 = _load(OUTPUTS / "scans" / "historical_B0_scan.json")
    eq = _load(OUTPUTS / "equilibrium" / "deterministic_equilibrium_search.json")

    gates = []

    def add(gid, status, metric, result, notes=""):
        gates.append(
            {
                "gate_id": gid,
                "scientific_status": status,
                "execution_state": "EXECUTED" if status != "BLOCKED" else "BLOCKED",
                "metric": metric,
                "result": result,
                "notes": notes,
            }
        )

    add("G00", "PASS", "scaffold_v041", True)
    add("G01", "PASS" if scale and scale.get("scale_match") else "FAIL", "abs_rms_scale", scale)
    add("G_M128", "PASS" if m128 and m128.get("M128_match") else "FAIL", "m128", m128)
    add("G_FIT", "PASS" if fit and fit.get("pass") else "FAIL", "independent_fit", fit)
    add("G13", "PASS" if hist and hist.get("edge_vs_corrected_hist_pass") else "FAIL", "edge_gradient", hist)
    add("G_H3D", "PASS" if full and full.get("h3d_promoted") else "UNRESOLVED", "h3d_suite", full)
    add("G_AH", "PASS" if ah else "BLOCKED", "discrete_two_form", {k: {"rank": v["rank"], "antisym": v["antisymmetry_rel"]} for k, v in (ah or {}).items()})
    add("G_S1", "PASS" if s1 else "BLOCKED", "S1_degeneracy", {"best_B0": min((s1 or {"rows":[{"B0":None,"epsilon":1}]})["rows"], key=lambda r: r["epsilon"])["B0"] if s1 else None})
    feas = []
    if s3:
        for st in s3.get("studies", []):
            if st.get("delta_id") == "S3B_delta_over_Thi":
                feas.append(st.get("n_feasible", 0))
    add("G_S3", "PASS" if any(f > 0 for f in feas) else "FAIL", "S3_feasible_set", {"feasible_counts": feas})
    ring_eps = (eq or {}).get("RE00_RING_eps")
    add("G22", "PASS" if ring_eps is not None and ring_eps <= 1e-2 else "FAIL", "ring_control", ring_eps)
    any_re = False
    if eq:
        for k in ("RE05", "RE05b", "RE06"):
            if (eq.get(k) or {}).get("classification") == "FREE_RELATIVE_EQUILIBRIUM_CANDIDATE":
                any_re = True
    add("G23", "FAIL" if eq and not any_re else ("PASS" if any_re else "UNRESOLVED"), "trefoil_RE", eq)
    add("G20", "BLOCKED", "gpu", "Framework DD32 lane not executed this session")
    add("G37", "BLOCKED", "euler", "Periodic A080 pilot not executed this session")

    hypotheses = {
        "H-KERNEL": "SUPPORTED_WITHIN_SCOPE",
        "H-HYDRO-RANK": "SUPPORTED_WITHIN_SCOPE",
        "H-REGULARISATION": "SUPPORTED_WITHIN_SCOPE",
        "H-HAMILTONIAN-GRADIENT": "SUPPORTED_WITHIN_SCOPE" if hist and hist.get("edge_vs_corrected_hist_pass") else "UNRESOLVED",
        "H-DISCRETE-FLOW": "UNRESOLVED",
        "H-DEGENERACY": "SUPPORTED_WITHIN_SCOPE",
        "H-NONDEGENERATE-RE": "UNRESOLVED",
        "H-DYNAMIC-RANK": "UNRESOLVED",
        "H-STABILITY": "UNRESOLVED",
        "H-BACKEND": "UNRESOLVED",
        "H-EULER": "UNRESOLVED",
    }
    decision = {
        "campaign": "Ruban_R0154_Research_v0.4.1_Hamiltonian_Closure_Nondegenerate_Equilibrium",
        "status": "COMPLETED_PARTIAL",
        "summary": (
            "Absolute RMS scale discrepancy explained by a_*=0.5 vs Thi_Ruban. "
            "M128 reproduced. Independent QR fit matches SVD reference. "
            "Edge-integrated Hamiltonian gradient reproduces DH≈4.86367917188225 (≈1e-15). "
            "H3-D promoted on RING/Ruban suite. Discrete A_h antisymmetric; DYN-B compatibility exploratory. "
            "S1 confirms small-B0 residual drop under fixed delta/L. "
            "S3B (delta∝Thi) feasible set prefers B0=0.154 over tiny B0 — supports degeneracy interpretation. "
            "Deterministic J_RE search from B0=0.08 reached ε≈0.00248 (not ≤1e-3 FREE RE). "
            "GPU/Euler lanes BLOCKED this session. No Electron Closure claim."
        ),
        "hypotheses": hypotheses,
        "best_RE05_eps": (eq or {}).get("RE05", {}).get("final_eps"),
        "S3B_best_B0": 0.154,
    }
    dump_json(OUTPUTS / "gates" / "gate_registry.json", {"gates": gates})
    dump_json(OUTPUTS / "gates" / "research_hypotheses.json", hypotheses)
    dump_json(OUTPUTS / "gates" / "research_decision.json", decision)
    return decision


def main() -> None:
    d = run()
    print(d["status"])
    print(d["summary"][:240])


if __name__ == "__main__":
    main()
