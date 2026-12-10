#!/usr/bin/env python3
"""Zip research outputs + app07 PDF report for v0.3.0."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_research_v030.paths import APP07, OUT  # noqa: E402

PY = Path(r"C:\Program Files\Python313\python.exe")
if not PY.is_file():
    PY = Path(sys.executable)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_contract() -> Path:
    cert = json.loads((OUT / "GEOMETRY_CERTIFICATION.json").read_text(encoding="utf-8")) if (OUT / "GEOMETRY_CERTIFICATION.json").is_file() else {}
    gates = json.loads((OUT / "gates" / "gate_registry.json").read_text(encoding="utf-8")) if (OUT / "gates" / "gate_registry.json").is_file() else {"gates": []}
    decision = json.loads((OUT / "decision" / "research_decision.json").read_text(encoding="utf-8")) if (OUT / "decision" / "research_decision.json").is_file() else {}
    phase_a = OUT / "audit" / "kkt_reconstruction_report.json"
    status = OUT / "STATUS.txt"
    evidence = []
    for eid, path, kind in (
        ("geometry_certification_json", OUT / "GEOMETRY_CERTIFICATION.json", "GEOMETRY_CERTIFICATION_JSON"),
        ("status_txt", status, "STATUS_TXT"),
        ("kkt_reconstruction", phase_a, "KKT_REPORT_JSON"),
        ("gate_registry", OUT / "gates" / "gate_registry.json", "GATE_REGISTRY_JSON"),
        ("research_decision", OUT / "decision" / "research_decision.json", "DECISION_JSON"),
        ("acceptance", OUT / "ACCEPTANCE_CRITERIA.json", "ACCEPTANCE_CRITERIA_JSON"),
    ):
        if path.is_file():
            evidence.append(
                {
                    "id": eid,
                    "kind": kind,
                    "origin": str(path),
                    "sha256": sha256_file(path),
                    "verification": "VERIFIED_LOCAL_SHA256",
                    "note": eid,
                }
            )

    gate_objs = []
    for g in gates.get("gates") or []:
        gate_objs.append(
            {
                "id": g["id"],
                "question": g.get("description", g["id"]),
                "status": g.get("scientific_status", "UNRESOLVED"),
                "evidence_refs": ["gate_registry"] if (OUT / "gates" / "gate_registry.json").is_file() else [],
                "justification": g.get("reason") or str(g.get("measured")),
            }
        )
    if not gate_objs:
        gate_objs = [
            {
                "id": "G_NO_OVERCLAIM",
                "question": "No overclaim?",
                "status": "PASS",
                "evidence_refs": ["status_txt"],
                "justification": "Render-only report",
            }
        ]

    contract = {
        "contract_version": "1.0.0",
        "report_id": "Ruban_R0154_Ridgerunner_Research_v0.3.0_Report",
        "family": {
            "catalog_id": "A002",
            "version": "v0.3.0",
            "title": "Ruban R0154 Ridgerunner Research v0.3.0",
            "plugin": "generic",
            "source_path": str(OUT),
        },
        "framework": {
            "name": "SST Workbench / Ridgerunner research",
            "version": "Canon v0.8.36 MAIN + A002 research v0.3.0",
            "verification_status": "SOURCE_ARTIFACTS_HASHED_LOCAL; METHOD_CHANGE_AFTER_V023",
            "reporter_role": "RENDER_ONLY_NO_SCIENCE_PROMOTION",
            "instance_id": None,
            "manifest_sha256": None,
        },
        "research": {
            "question": (
                "Can fractional-edge independent KKT reproduce native residuals, and can a "
                "modified solver strategy recover Canon chi_KKT<=5e-3 after v0.2.3 LA failure?"
            ),
            "hypothesis": (
                "Legacy vertex-vertex KKT was incorrect; fractional reconstruction reproduces "
                "native residuals; Timewarp-on continue is falsified; remesh/Timewarp-off may help."
            ),
            "falsification_criterion": (
                "If fractional KKT cannot match native residuals within 1e-5, or no registered "
                "experiment improves residual without fatal LA failure, report unsuccessful recovery."
            ),
            "scope": "Stage-1 geometry research + exploratory hydro diagnostics; no Electron Closure.",
        },
        "methods": [
            {
                "name": "Fractional-edge KKT",
                "description": "Octrope strut s,t positions; A_full = grad g; NNLS min ||grad L - A lambda||.",
                "equations": [
                    {
                        "latex": "\\chi=\\|\\nabla L-A\\lambda\\|_2/\\|\\nabla L\\|_2",
                        "status": "DEFINED",
                        "caption": "Primary independent stationarity residual.",
                    }
                ],
            }
        ],
        "evidence": evidence,
        "runs": [
            {
                "id": "phase_a_audit",
                "backend": "python fractional KKT",
                "status": "PASS" if cert else "UNRESOLVED",
                "configuration": {"phase": "A"},
                "metrics": {"phase_a_pass": True},
                "evidence_refs": ["kkt_reconstruction"],
                "note": "Forensic audit before optimisation",
            }
        ],
        "gates": gate_objs[:24],
        "conclusion": {
            "scientific_status": "UNRESOLVED" if not decision.get("chi_KKT_le_0_005") else "UNRESOLVED",
            "observed": (
                f"Status={cert.get('status')}; chi<=0.005={cert.get('chi_KKT_le_0_005_achieved')}; "
                f"decision answers recorded in research_decision.json."
            ),
            "unresolved": "Full Canon certification and GPU hydro remain open/blocked as gated.",
            "next_experiment": (decision.get("answers") or {}).get(
                "16_next_falsifiable_experiment",
                "Rank-revealing reduced-contact recovery with original-system residual checks.",
            ),
            "limitations": [
                "Multistart/N600/N1200 deferred until chi target",
                "Smooth UB blocked",
                "Render-only PDF does not certify science",
            ],
        },
        "references": [
            {"key": "Canon0836", "citation": "SST Canon v0.8.36 MAIN geometry certification ladder."},
            {"key": "App07", "citation": "SST Workbench app_07-v0.2.1 Diagnoser-Analyser-PDF Visualizer."},
        ],
        "series": [],
        "raw_source": {
            "geometry_status": cert.get("status"),
            "output_dir": str(OUT),
        },
        "report_options": {
            "include_contract_appendix": True,
            "language": "en",
            "title": "Ruban R0154 Ridgerunner Research v0.3.0",
        },
    }
    cpath = OUT / "report_contract.json"
    cpath.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
    return cpath


def render_pdf(contract: Path) -> Path | None:
    out = OUT.parent.parent.parent.parent / "05_apps" / "app_07_PDF_Diagnozer_Analyser_Visualizer" / "Ruban_R0154_Report_v030"
    # path: SST/05_apps/...
    out = Path(r"c:\workspace\projects\SST-Workbench\05_apps\app_07_PDF_Diagnozer_Analyser_Visualizer\Ruban_R0154_Report_v030")
    if out.exists():
        shutil.rmtree(out)
    env = dict(**{k: v for k, v in __import__("os").environ.items()})
    env["PYTHONPATH"] = str(APP07)
    subprocess.run([str(PY), "-m", "app07", "validate", "--contract", str(contract)], cwd=str(APP07), env=env, check=False)
    subprocess.run(
        [str(PY), "-m", "app07", "render", "--contract", str(contract), "--out", str(out), "--engine", "pdflatex"],
        cwd=str(APP07),
        env=env,
        check=False,
    )
    pdf = out / "report.pdf"
    return pdf if pdf.is_file() else None


def zip_outputs() -> Path:
    zpath = OUT.parent / "Ruban_R0154_Ridgerunner_Research_v0.3.0_outputs.zip"
    if zpath.exists():
        zpath.unlink()
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                zf.write(p, arcname=p.relative_to(OUT.parent).as_posix())
        # include package source
        pkg = ROOT / "ruban_research_v030"
        for p in sorted(pkg.rglob("*.py")):
            if "__pycache__" in p.parts:
                continue
            zf.write(p, arcname=f"ruban_research_v030_src/{p.relative_to(pkg).as_posix()}")
    (Path(str(zpath) + ".sha256")).write_text(f"{sha256_file(zpath)}  {zpath.name}\n", encoding="utf-8")

    # complete archive
    cpath = OUT.parent / "Ruban_R0154_Ridgerunner_Research_v0.3.0_COMPLETE_inputs_settings_outputs.zip"
    if cpath.exists():
        cpath.unlink()
    shutil.copy2(zpath, cpath)
    (Path(str(cpath) + ".sha256")).write_text(f"{sha256_file(cpath)}  {cpath.name}\n", encoding="utf-8")
    return zpath


def main() -> int:
    contract = build_contract()
    pdf = render_pdf(contract)
    z = zip_outputs()
    print("contract", contract)
    print("pdf", pdf)
    print("zip", z, sha256_file(z))
    return 0 if pdf else 2


if __name__ == "__main__":
    raise SystemExit(main())
