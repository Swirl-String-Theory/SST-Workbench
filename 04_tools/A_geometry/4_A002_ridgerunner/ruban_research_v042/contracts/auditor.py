"""P0 experiment-contract auditor: reject silent substitutions before production RE."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from ruban_research_v042.constants import (
    FORBIDDEN_SOLVER_SUBSTITUTIONS,
    RE_EPS_RING_MAX,
    REQUIRED_SOLVER,
)
from ruban_research_v042.hashutil import dump_json
from ruban_research_v042.paths import MANIFESTS, OUTPUTS, ensure_out_dirs


REQUIRED_KEYS = (
    "solver",
    "Gamma",
    "delta",
    "I_star_norm",
    "Thi",
    "Thi_source",
    "Ng",
    "K",
    "geometry_hash",
    "parent_manifest_hash",
    "exit_status",
    "objective",
    "eps_threshold",
)


def load_manifest(path: Path | None = None) -> dict[str, Any]:
    p = path or (MANIFESTS / "experiment_manifest.json")
    return json.loads(p.read_text(encoding="utf-8"))


def audit_experiment_record(record: dict[str, Any], *, manifest: dict[str, Any] | None = None) -> dict[str, Any]:
    """Pre/post-flight audit. Returns PASS/FAIL with reasons."""
    m = manifest or load_manifest()
    reasons: list[str] = []
    optional_none = {"parent_manifest_hash"}  # may be unset until manifest hash freeze
    for k in REQUIRED_KEYS:
        if k not in record:
            reasons.append(f"missing_required:{k}")
        elif record[k] is None and k not in optional_none:
            reasons.append(f"missing_required:{k}")

    solver = str(record.get("solver", ""))
    if solver != REQUIRED_SOLVER:
        reasons.append(f"solver_not_trust_constr:{solver}")
    if solver in FORBIDDEN_SOLVER_SUBSTITUTIONS or any(
        s.lower() in solver.lower() for s in ("L-BFGS", "SLSQP", "TNC", "COBYLA")
    ):
        reasons.append(f"forbidden_solver_substitution:{solver}")

    if record.get("Thi_source") in (None, "polygonal_thickness_proxy", "vertex_proxy"):
        reasons.append("banned_thickness_proxy_in_feasibility")
    if record.get("Thi") is None:
        reasons.append("missing_true_Thi")
    if record.get("I_star_norm") is None:
        reasons.append("missing_impulse_target")
    if record.get("delta") is None:
        reasons.append("missing_delta")
    if record.get("delta_changed_mid_scan") is True and record.get("protocol", "").startswith("S3"):
        reasons.append("S3_delta_changed_mid_scan")
    if record.get("parent_manifest_hash") and m.get("manifest_hash"):
        if record["parent_manifest_hash"] != m["manifest_hash"]:
            reasons.append("wrong_parent_manifest_hash")
    if record.get("objective") not in (None, "J_RE", "nabla_K", "K_stationary"):
        # allow listed objectives only for RE records
        if record.get("kind") == "RE":
            reasons.append(f"unexpected_objective:{record.get('objective')}")
    if record.get("exit_status") in (None, ""):
        reasons.append("missing_exit_status")
    thr = record.get("eps_threshold")
    if thr is not None and float(thr) > RE_EPS_RING_MAX + 1e-15:
        reasons.append(f"threshold_loosened:{thr}")
    if record.get("claimed_backend") == "GPU" and not record.get("gpu_evidence"):
        reasons.append("cpu_claimed_as_gpu")
    if record.get("K") is not None and record.get("Ng") is not None:
        if int(record["Ng"]) <= 2 * int(record["K"]):
            reasons.append("Ng_not_distinct_from_Fourier_K")

    status = "PASS" if not reasons else "FAIL"
    return {"status": status, "reasons": reasons, "record_id": record.get("id")}


def _base_valid_record() -> dict[str, Any]:
    return {
        "id": "C00_valid",
        "kind": "RE",
        "solver": "trust-constr",
        "Gamma": 6.283185307179586,
        "delta": 0.007692465,
        "I_star_norm": 2.52089996,
        "Thi": 0.15,
        "Thi_source": "method_b_octrope",
        "Ng": 256,
        "K": 8,
        "geometry_hash": "abc",
        "parent_manifest_hash": None,
        "exit_status": "converged",
        "objective": "J_RE",
        "eps_threshold": 1e-3,
        "protocol": "S3B",
        "delta_changed_mid_scan": False,
        "claimed_backend": "CPU",
        "gpu_evidence": None,
    }


def run_negative_controls() -> dict[str, Any]:
    """Ten substitutions that must be rejected; one valid record must PASS."""
    cases: list[tuple[str, dict[str, Any]]] = []
    valid = _base_valid_record()

    def mut(name: str, **kw: Any) -> None:
        r = deepcopy(valid)
        r["id"] = name
        r.update(kw)
        cases.append((name, r))

    mut("C00_LBFGS_for_trust", solver="L-BFGS-B")
    mut("C01_missing_Thi", Thi=None)
    mut("C02_missing_impulse", I_star_norm=None)
    mut("C03_S3_delta_change", protocol="S3B", delta_changed_mid_scan=True)
    mut("C04_wrong_parent_hash", parent_manifest_hash="deadbeef", _need_manifest_hash=True)
    mut("C05_wrong_objective", objective="velocity_residual_LS")
    mut("C06_missing_geometry", geometry_hash=None)
    mut("C07_missing_exit", exit_status=None)
    mut("C08_threshold_loosened", eps_threshold=1e-2)
    mut("C09_cpu_as_gpu", claimed_backend="GPU", gpu_evidence=None)
    mut("C10_proxy_thickness", Thi_source="polygonal_thickness_proxy")

    results = []
    # Inject manifest hash expectation for C04
    manifest = {"manifest_hash": "expected_parent_hash"}
    for name, rec in cases:
        if rec.pop("_need_manifest_hash", False):
            audit = audit_experiment_record(rec, manifest=manifest)
        else:
            audit = audit_experiment_record(rec, manifest={"manifest_hash": None})
        results.append({"name": name, "expected": "FAIL", "got": audit["status"], "reasons": audit["reasons"]})

    valid_audit = audit_experiment_record(valid, manifest={"manifest_hash": None})
    results.append(
        {
            "name": "C_VALID",
            "expected": "PASS",
            "got": valid_audit["status"],
            "reasons": valid_audit["reasons"],
        }
    )

    all_neg_fail = all(r["got"] == "FAIL" for r in results if r["name"] != "C_VALID")
    valid_pass = valid_audit["status"] == "PASS"
    overall = "PASS" if all_neg_fail and valid_pass else "FAIL"
    out = {
        "phase": "P0",
        "overall": overall,
        "n_negative": sum(1 for r in results if r["name"] != "C_VALID"),
        "results": results,
        "block_production_RE": overall != "PASS",
    }
    ensure_out_dirs()
    dump_json(OUTPUTS / "contracts" / "p0_negative_controls.json", out)
    dump_json(OUTPUTS / "contracts" / "p0_status.json", {"status": overall, "block_production_RE": overall != "PASS"})
    return out


_P0_CACHE: dict[str, Any] | None = None


def require_p0_pass() -> None:
    """Raise if production RE is attempted before P0 PASS."""
    global _P0_CACHE
    status_path = OUTPUTS / "contracts" / "p0_status.json"
    if status_path.is_file():
        st = json.loads(status_path.read_text(encoding="utf-8"))
        if st.get("status") == "PASS":
            return
        raise RuntimeError(f"P0 contract enforcement blocked production RE: {st}")
    if _P0_CACHE is None:
        _P0_CACHE = run_negative_controls()
    if _P0_CACHE.get("overall") != "PASS":
        raise RuntimeError("P0 contract enforcement failed; production RE blocked")
