#!/usr/bin/env python3
"""app07 contract for Ruban R0154 v0.3.4. Missing files raise. Null measurements stay null."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

A002 = Path(__file__).resolve().parents[1]
PKG = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.4"
OUT_CONTRACT = A002 / "Outputs_Ruban" / "Ruban_R0154_v0.3.4_report_contract.json"


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _need(path: Path) -> Any:
    if not path.is_file():
        raise FileNotFoundError(f"contract input missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _ascii_tex(text: str) -> str:
    """pdflatex path cannot consume raw Greek/math unicode from evidence strings."""
    repl = {
        "β": "beta",
        "β": "beta",
        "∈": " in ",
        "→": "->",
        "–": "-",
        "—": "-",
        "χ": "chi",
        "ε": "eps",
        "δ": "delta",
        "≤": "<=",
        "≥": ">=",
        "≈": "~=",
        "·": "*",
        "×": "x",
        "“": '"',
        "”": '"',
        "‘": "'",
        "’": "'",
    }
    out = str(text)
    for src, dst in repl.items():
        out = out.replace(src, dst)
    # Drop remaining non-ASCII to keep pdflatex deterministic.
    return out.encode("ascii", errors="replace").decode("ascii")


def _map_gate_status(scientific: str | None, execution: str | None) -> str:
    sci = (scientific or "UNRESOLVED").upper()
    exe = (execution or "").upper()
    if sci == "PASS":
        return "PASS"
    if sci == "FAIL":
        return "FAIL"
    if sci == "BLOCKED" or exe in {"NOT_EXECUTED", "BLOCKED"}:
        if exe == "NOT_EXECUTED" and sci in {"BLOCKED", "UNRESOLVED", None, ""}:
            return "NOT_EXECUTED" if exe == "NOT_EXECUTED" else "BLOCKED"
        return "BLOCKED"
    if sci == "UNRESOLVED":
        return "UNRESOLVED"
    return "UNRESOLVED"


def main() -> int:
    status = _need(PKG / "decision" / "STATUS.json")
    gates_doc = _need(PKG / "gates" / "gate_registry.json")
    eq = _need(PKG / "experiments" / "eqmult_finish.json")
    geom = _need(PKG / "experiments" / "geometry_matrix.json")
    hydro = _need(PKG / "hydrodynamics" / "summary.json")
    scale = _need(PKG / "hydrodynamics" / "scale_covariance_report.json")
    protocol_c = _need(PKG / "hydrodynamics" / "matched_thickness_comparison.json")
    clean = _need(PKG / "gates" / "cleanroom.json")
    gpu = _need(PKG / "hydrodynamics" / "gpu_parity.json")

    evidence_paths = {
        "status_json": PKG / "decision" / "STATUS.json",
        "status_md": PKG / "STATUS.md",
        "gate_registry": PKG / "gates" / "gate_registry.json",
        "eqmult_finish": PKG / "experiments" / "eqmult_finish.json",
        "geometry_matrix": PKG / "experiments" / "geometry_matrix.json",
        "hydro_summary": PKG / "hydrodynamics" / "summary.json",
        "scale_covariance": PKG / "hydrodynamics" / "scale_covariance_report.json",
        "protocol_c": PKG / "hydrodynamics" / "matched_thickness_comparison.json",
        "cleanroom": PKG / "gates" / "cleanroom.json",
        "force_linearity": PKG / "audit" / "eqmult_force_linearity.json",
        "gpu_parity": PKG / "hydrodynamics" / "gpu_parity.json",
    }
    evidence = []
    for eid, path in evidence_paths.items():
        if not path.is_file():
            raise FileNotFoundError(path)
        evidence.append(
            {
                "id": eid,
                "kind": "STATUS_TXT" if path.suffix == ".md" else "DECISION_JSON",
                "origin": str(path),
                "sha256": _sha(path),
                "verification": "VERIFIED_LOCAL_SHA256",
                "note": eid,
            }
        )

    # Evidence map for gate refs.
    gate_evidence = {
        "G_EQMULT_LADDER_COMPLETE": ["eqmult_finish"],
        "G_EQMULT_FORCE_LINEARITY": ["force_linearity", "eqmult_finish"],
        "G_GEOMETRY_MATRIX": ["geometry_matrix"],
        "G_N600_EXPLORATORY": ["geometry_matrix"],
        "G_HYDRO_SEGMENT": ["hydro_summary"],
        "G_HYDRO_FIXED_EDGE": ["hydro_summary"],
        "G_HYDRO_LANES": ["hydro_summary"],
        "G_HYDRO_DELTA_LADDER": ["protocol_c", "hydro_summary"],
        "G_HYDRO_SCALE": ["scale_covariance"],
        "G_HYDRO_GPU": ["gpu_parity", "hydro_summary"],
        "G_CONTACT_COMPLETENESS": ["geometry_matrix", "status_json"],
        "G_KKT_FULL_CONDITIONS": ["geometry_matrix", "status_json"],
        "G_EQMULT_DECAY_CONTINUATION": ["geometry_matrix"],
        "G_REDISTRIBUTION_SAFETY": ["geometry_matrix"],
        "G_CLEANROOM": ["cleanroom"],
    }

    app_gates = []
    for g in gates_doc.get("gates") or status.get("gates") or []:
        gid = str(g["id"])
        mapped = _map_gate_status(g.get("scientific_status"), g.get("execution_state"))
        # NOT_EXECUTED is allowed for gates in schema.
        if mapped == "NOT_EXECUTED" and g.get("execution_state") != "NOT_EXECUTED":
            mapped = "BLOCKED"
        refs = gate_evidence.get(gid, ["status_json", "gate_registry"])
        justification = _ascii_tex(
            str(g.get("reason") or g.get("description") or "measured from frozen evidence")
        ).strip()
        if mapped == "PASS" and not justification:
            justification = "PASS recorded from frozen evidence JSON"
        app_gates.append(
            {
                "id": gid,
                "question": _ascii_tex(str(g.get("question") or g.get("description") or gid)),
                "status": mapped,
                "evidence_refs": refs,
                "justification": justification,
            }
        )
    if not app_gates:
        raise RuntimeError("no gates to render")

    best = eq.get("best_intermediate") or {}
    e04 = ((geom.get("P00") or {}).get("E04") or {}).get("audit") or {}
    e03 = ((geom.get("P00") or {}).get("E03") or {}).get("audit") or {}
    g04 = next((r for r in (geom.get("rows") or []) if r.get("id") == "G04"), {})
    g06 = next((r for r in (geom.get("rows") or []) if r.get("id") == "G06"), {})
    g08 = next((r for r in (geom.get("rows") or []) if r.get("id") == "G08"), {})
    g09 = next((r for r in (geom.get("rows") or []) if r.get("id") == "G09"), {})
    primary_c = (protocol_c.get("primary") or {})
    scale_summary = scale.get("summary") or {}

    # Series: EqMultiplier intermediate ladder S(β)
    std_rows = sorted(
        [r for r in (eq.get("standardised_rows") or []) + (eq.get("new_rows") or []) if r.get("beta") is not None and r.get("S") is not None],
        key=lambda r: float(r["beta"]),
    )
    series = []
    if len(std_rows) >= 2:
        series.append(
            {
                "name": "EqMultiplier ladder joint score S(beta) on E04 smoke parent",
                "x": [float(r["beta"]) for r in std_rows],
                "y": [float(r["S"]) for r in std_rows],
                "x_label": "EqMultiplier beta",
                "y_label": "joint score S",
                "source_evidence": "eqmult_finish",
                "note": "Lower S is better. Endpoints beta=0 and beta=1 included for context.",
            }
        )
    delta_rows = [r for r in (protocol_c.get("rows") or []) if r.get("ratio_T05_over_ruban") is not None]
    if len(delta_rows) >= 2:
        series.append(
            {
                "name": "Protocol C eps ratio T05/Ruban vs delta/Thi",
                "x": [float(r["delta_ratio"]) for r in delta_rows],
                "y": [float(r["ratio_T05_over_ruban"]) for r in delta_rows],
                "x_label": "delta / Thi",
                "y_label": "eps_T05 / eps_Ruban",
                "source_evidence": "protocol_c",
                "note": "Exploratory ranking only; not a Canon pass.",
            }
        )

    observed = _ascii_tex(
        f"overall={status.get('overall_scientific_status')}; "
        f"best_intermediate_beta={best.get('beta')}; best_intermediate_S={best.get('S')}; "
        f"E04_parent_S={e04.get('S')}; E04_parent_chi={e04.get('chi_complete')}; "
        f"E03_parent_chi={e03.get('chi_complete')}; "
        f"G04_S={g04.get('S')}; G06_redist_accepted={g06.get('redistribution_accepted')}; "
        f"G08={g08.get('execution_state')}; G09={g09.get('execution_state')}; "
        f"protocol_C_ratio={primary_c.get('ratio_T05_over_ruban')}; "
        f"scale_corrected_max_Ev={scale_summary.get('polygonal_corrected_max_Ev')}; "
        f"gpu={gpu.get('scientific_status')} dd32_rel={gpu.get('rel_err_dd32_vs_python_fp64')} "
        f"improve={gpu.get('dd32_improvement_vs_fp32')} a770={gpu.get('used_arc_a770')}; "
        f"cleanroom={clean.get('scientific_status')}"
    )

    contract = {
        "contract_version": "1.0.0",
        "report_id": "Ruban_R0154_Ridgerunner_Research_v0.3.4_Report",
        "family": {
            "catalog_id": "A002",
            "version": "v0.3.4",
            "title": "Ruban R0154 Ridgerunner Research v0.3.4 - Protocol Completion",
            "plugin": "generic",
            "source_path": str(PKG),
        },
        "framework": {
            "name": "SST Workbench / Ridgerunner research",
            "version": "Canon v0.8.36 MAIN + A002 research tooling v0.3.4",
            "verification_status": "RENDER_ONLY",
            "reporter_role": "RENDER_ONLY_NO_SCIENCE_PROMOTION",
            "instance_id": None,
            "manifest_sha256": None,
        },
        "research": {
            "question": (
                "Does finishing the approved v0.3.3 protocol gaps (EqMultiplier ladder, "
                "rewired continuation matrix, redistribution safety, fixed-edge hydro lanes) "
                "produce a locally certified geometry under unchanged Canon thresholds?"
            ),
            "hypothesis": (
                "H-EQ-LOCAL remains a candidate only if original-objective chi, edges, full thickness, "
                "contacts and a topology certificate all pass after contracted patched-EqMultiplier runs. "
                "H-HYDRO evaluates fixed-geometry velocities independently of joint PASS."
            ),
            "falsification_criterion": (
                "Local certification fails when thickness, contacts, topology, or original-objective chi "
                "is missing or outside frozen Canon thresholds, or when promotion gates are not met."
            ),
            "scope": (
                "v0.3.4 protocol completion only. No new RR architecture. Canon thresholds unchanged. "
                "A negative result is a result. Historical v0.3.0-v0.3.3 outputs remain immutable."
            ),
        },
        "methods": [
            {
                "name": "Patched EqMultiplier continuation",
                "description": (
                    "Isolated patched executable honours --EqForceOn --EqMultiplier=beta. "
                    "Production ridge-prefix binary is never overwritten."
                ),
                "equations": [
                    {
                        "latex": r"f_{\mathrm{eq}}(\beta)=\beta\,f_{\mathrm{eq}}(1)",
                        "status": "DEFINED",
                        "caption": "Independent eqForce linearity probe.",
                    }
                ],
            },
            {
                "name": "Fixed-edge hydrodynamic evaluation",
                "description": (
                    "No equidistribution. Midpoint quadrature on each edge keeps the geometry hash identical."
                ),
                "equations": [
                    {
                        "latex": r"x_{j,k}=X_j+\frac{k+1/2}{M}(X_{j+1}-X_j),\quad w_{j,k}=\ell_j/M",
                        "status": "DEFINED",
                        "caption": "Fixed-edge sample points and weights.",
                    }
                ],
            },
            {
                "name": "Redistribution primal feasibility",
                "description": (
                    "Nonlinear thickness may not drop relative to the parent by more than TOL_PRIMAL_FEAS_REL, "
                    "and Thi < a_target is never accepted."
                ),
                "equations": [
                    {
                        "latex": r"\mathrm{Thi}_{\mathrm{after}}\ge\mathrm{Thi}_{\mathrm{parent}}(1-\varepsilon_{\mathrm{primal}})",
                        "status": "DEFINED",
                        "caption": "Frozen redistribution acceptance (epsilon_primal = 1e-8).",
                    }
                ],
            },
        ],
        "evidence": evidence,
        "runs": [
            {
                "id": "eqmult_ladder_finish",
                "backend": "patched ridgerunner_multithread_sst_eqmult_v033.exe",
                "status": "COMPLETED_EXPLORATORY",
                "configuration": {
                    "missing_betas": [0.01, 0.05],
                    "best_intermediate_beta": _num(best.get("beta")),
                },
                "metrics": {
                    "best_intermediate_beta": _num(best.get("beta")),
                    "best_intermediate_S": _num(best.get("S")),
                    "force_linearity_max_rel": _num((eq.get("force_linearity") or {}).get("max_rel_err")),
                    "ladder_complete_local": bool(eq.get("ladder_complete_local")),
                },
                "evidence_refs": ["eqmult_finish", "force_linearity"],
                "note": "Best intermediate excludes beta endpoints 0 and 1.",
            },
            {
                "id": "geometry_matrix_G03_G09",
                "backend": "production + patched ridgerunner under experiment contracts",
                "status": "COMPLETED_EXPLORATORY",
                "configuration": {
                    "best_beta": _num(geom.get("best_beta")),
                    "timewarp": False,
                },
                "metrics": {
                    "G04_S": _num(g04.get("S")),
                    "G04_chi": _num(g04.get("chi_complete")),
                    "G06_redistribution_accepted": bool(g06.get("redistribution_accepted")),
                    "G08_state": str(g08.get("execution_state")),
                    "G09_state": str(g09.get("execution_state")),
                    "E04_parent_S": _num(e04.get("S")),
                    "E03_parent_chi": _num(e03.get("chi_complete")),
                },
                "evidence_refs": ["geometry_matrix", "status_json"],
                "note": "Dual parents E03 stationarity and E04 smoke are preserved separately.",
            },
            {
                "id": "hydro_protocol_completion",
                "backend": "python analytic segment kernel / fixed-edge evaluation",
                "status": "COMPLETED_EXPLORATORY",
                "metrics": {
                    "protocol_C_ratio": _num(primary_c.get("ratio_T05_over_ruban")),
                    "corrected_max_Ev": _num(scale_summary.get("polygonal_corrected_max_Ev")),
                    "analytic_max_Ev": _num(scale_summary.get("analytic_max_Ev")),
                    "gpu_execution_state": str(gpu.get("execution_state")),
                    "gpu_precision": str(gpu.get("precision")),
                    "gpu_rel_err_dd32": _num(gpu.get("rel_err_dd32_vs_python_fp64")),
                    "gpu_improvement_vs_fp32": _num(gpu.get("dd32_improvement_vs_fp32")),
                    "gpu_used_arc_a770": bool(gpu.get("used_arc_a770")),
                },
                "evidence_refs": ["hydro_summary", "protocol_c", "scale_covariance", "gpu_parity"],
                "note": (
                    "GPU parity uses Framework v1.1.2 SYCL DD32 Biot-Savart worker on Arc A770; "
                    "sycl-ls alone is never a PASS."
                ),
            },
            {
                "id": "gpu_arc_a770_parity",
                "backend": "Framework v1.1.2 oneAPI SYCL DD32 / Intel Arc A770",
                "status": "PASS" if gpu.get("scientific_status") == "PASS" else str(gpu.get("scientific_status") or "BLOCKED"),
                "metrics": {
                    "rel_err_dd32_vs_python_fp64": _num(gpu.get("rel_err_dd32_vs_python_fp64")),
                    "dd32_improvement_vs_fp32": _num(gpu.get("dd32_improvement_vs_fp32")),
                    "threshold_dd32_rel": _num(gpu.get("threshold_dd32_rel")),
                    "threshold_min_improvement": _num(gpu.get("threshold_min_improvement")),
                    "used_arc_a770": bool(gpu.get("used_arc_a770")),
                    "N": _num(gpu.get("N")),
                },
                "evidence_refs": ["gpu_parity"],
                "note": str(gpu.get("note") or gpu.get("device_name") or "Arc A770 DD32 SYCL parity"),
            },
            {
                "id": "cleanroom_complete_archive",
                "backend": "python -m unittest in unpacked COMPLETE zip",
                "status": "PASS" if clean.get("scientific_status") == "PASS" else "FAIL",
                "metrics": {
                    "returncode": _num(clean.get("returncode")),
                    "workbench_on_path": bool(clean.get("workbench_on_path")),
                },
                "evidence_refs": ["cleanroom"],
                "note": "Unpack COMPLETE and run unit tests without Workbench on PYTHONPATH.",
            },
        ],
        "gates": app_gates,
        "series": series,
        "conclusion": {
            "scientific_status": "NEGATIVE_IN_SCANNED_REGIME",
            "observed": observed,
            "unresolved": (
                "Contact-set completeness remains UNRESOLVED without exhaustive strut certification. "
                "Writhe is not an isotopy certificate. Joint local certification was not achieved; "
                "G08 full polish and G09 N600 stayed BLOCKED because promotion was not eligible."
            ),
            "next_experiment": (
                "If a future campaign revisits joint geometry, keep fail-closed contracts and the "
                "TOL_PRIMAL_FEAS_REL redistribution rule; do not treat v0.3.3 decay as falsified "
                "merely because it was previously NOT_EXECUTED."
            ),
            "limitations": [
                "Rendering does not promote a gate.",
                "Writhe is not an isotopy certificate.",
                "Min-distance agreement is not contact-set completeness.",
                "The production ridgerunner executable is not the patched binary.",
                "Arc A770 GPU lane uses Framework v1.1.2 DD32 (FP32x2); DD32 is screening only, not IEEE FP64.",
            ],
        },
        "references": [
            {
                "key": "cantarella2002",
                "citation": "Cantarella, J. et al. On the minimum ropelength of knots and links. Invent. math. 150 (2002).",
            }
        ],
        "report_options": {
            "include_contract_appendix": True,
            "language": "en",
            "title": "Ruban R0154 Ridgerunner Research v0.3.4",
        },
    }

    text = json.dumps(contract, indent=2) + "\n"
    OUT_CONTRACT.write_text(text, encoding="utf-8")
    (PKG / "report_contract.json").write_text(text, encoding="utf-8")
    print(OUT_CONTRACT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
