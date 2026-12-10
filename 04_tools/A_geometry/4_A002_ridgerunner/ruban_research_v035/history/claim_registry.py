"""Frozen historical claim registry — written before execution; coverage updated after."""

from __future__ import annotations

from typing import Any

from ruban_research_v035.constants import CLAIM_NOT_EXECUTED
from ruban_research_v035.hashutil import dump_json
from ruban_research_v035.paths import MANIFESTS, ensure_out_dirs


def frozen_claims() -> list[dict[str, Any]]:
    """Every reproducible numerical/methodological claim from the v035 mandate."""
    claims: list[dict[str, Any]] = []

    def add(cid: str, title: str, task: str, **extra: Any) -> None:
        claims.append(
            {
                "claim_id": cid,
                "title": title,
                "task_id": task,
                "coverage": CLAIM_NOT_EXECUTED,
                "evidence_paths": [],
                "notes": [],
                **extra,
            }
        )

    for i in range(1, 13):
        add(f"SEED_CFG_{i:02d}", f"Original Ruban seed configuration {i}/12", "task_seed_catalogue")
    add("SEED_PRIMARY_XYZ", "Primary trefoil N512 XYZ SHA-256", "task_seed_primary")
    add("SEED_L_CONTINUOUS", "Continuous length integral L", "task_seed_length")
    add("SEED_L_N512", "N512 polygon length", "task_seed_length")
    add("SEED_ANTIPODAL_0_308", "|X(t+pi)-X(t)|=0.308", "task_seed_geometry")
    add("SEED_THI_BOUND", "Continuous Thi<=0.154 and Rop_smooth>=83.7729", "task_seed_geometry")
    add("SEED_THI_POLY", "Polygonal thickness 0.15396231608079675", "task_seed_thickness")
    add("SEED_ROP_POLY", "Polygonal ropelength 83.7910009226", "task_seed_thickness")

    add("KKT_V020_VV", "Historical vertex-vertex KKT failure v0.2.0", "task_kkt_historical_vv", lane="A")
    add("KKT_V021_FRAC", "v0.2.1 fractional-strut KKT", "task_kkt_chat_v021")
    add("KKT_V022_FRAC", "v0.2.2 fractional-strut KKT", "task_kkt_chat_v022")
    add("KKT_MISSING_MINRAD_V030", "Missing MinRad columns v0.3.0", "task_kkt_neg_missing_kink", lane="A")
    add("THI_MINRAD_ONLY_V031", "Incorrect MinRad-only thickness v0.3.1", "task_thi_minrad_only", lane="A")
    add("KKT_T05_STRUT", "T05 full strut-only KKT", "task_kkt_t05")
    add("KKT_T05_FULL", "T05 full strut+kink KKT", "task_kkt_t05")
    add("KKT_T05_SHAPE", "T05 matrix 900x433 / 427 struts / 6 kinks", "task_kkt_t05")
    add("KKT_T05_VERTICES", "Kink vertices 64,65,164,165,264,265", "task_kkt_t05")
    add("KKT_NATIVE_INDEP_GAP", "Native vs independent KKT ~1.54e-9", "task_kkt_t05")

    add("COND_NATIVE", "Native solver conditioning history", "task_conditioning")
    add("EQMULT_OVERWRITE", "EqMultiplier overwrite and repair", "task_eqmult_history")
    add("HYDRO_SCALE_COV_FAIL", "Historical scale-covariance failure", "task_hydro_scale_hist", lane="A")
    add("HYDRO_SCALE_COV_FIX", "Corrected scale-covariance", "task_hydro_scale_corr", lane="B")
    add("ACTIVE_SET_TOL", "Active-set tolerance sensitivity", "task_active_set")
    add("RANKING_OLD", "Historical candidate ranking S_old", "task_ranking")
    add("RANKING_JOINT", "Corrected joint ranking S_joint", "task_ranking")
    add("G05_DECAY", "G05 decreasing-multiplier continuation", "task_g05")
    add("G06_DIAG", "G06 redistribution diagnostics", "task_g06_hist")
    add("G06_RECON", "G06 alpha=0.0625 reconstruction", "task_g06_recon")

    add("BS_PROTO_B", "Pure Biot-Savart matched-length Protocol B", "task_chat_audit_b")
    add("BS_PROTO_C", "Pure Biot-Savart matched-thickness Protocol C", "task_chat_audit_c")
    add("BS_SEGMENT", "Analytical segment integration regression", "task_bs_segment")
    add("BS_PROJ_FIT", "Projected normal fit reference", "task_proj_fit")

    add("REPORT_PROVENANCE", "Historical report and provenance inconsistencies", "task_report_audit")
    add("CANDIDATE_REGISTRY", "Historical candidate registry / Pareto", "task_candidates")
    return claims


def write_frozen_registry() -> dict[str, Any]:
    ensure_out_dirs()
    doc = {
        "frozen_before_execution": True,
        "campaign": "v0.3.5",
        "policy": (
            "ChatGPT numerical targets are untrusted regression evidence. "
            "A discrepancy is a valid research result. Never alter the model to force agreement."
        ),
        "claims": frozen_claims(),
    }
    dump_json(MANIFESTS / "historical_claim_registry.json", doc)
    return doc


def update_claim_coverage(claim_id: str, coverage: str, *, evidence: list[str] | None = None, note: str | None = None) -> None:
    path = MANIFESTS / "historical_claim_registry.json"
    import json

    if not path.is_file():
        write_frozen_registry()
    doc = json.loads(path.read_text(encoding="utf-8"))
    for c in doc["claims"]:
        if c["claim_id"] == claim_id:
            c["coverage"] = coverage
            if evidence:
                c["evidence_paths"] = list(evidence)
            if note:
                c.setdefault("notes", []).append(note)
            break
    dump_json(path, doc)


def main() -> int:
    doc = write_frozen_registry()
    print(f"frozen claims={len(doc['claims'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
