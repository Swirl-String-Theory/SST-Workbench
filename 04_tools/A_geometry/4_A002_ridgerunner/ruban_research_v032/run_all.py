#!/usr/bin/env python3
"""v0.3.2 campaign in the required order. Does not write v0.3.0 or v0.3.1 outputs."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_research_v031.evidence import jdump  # noqa: E402
from ruban_research_v032.paths import APP07, ONEAPI_SETVARS, OUT, PYTHON313, REPORT_CONTRACT  # noqa: E402


def scaffold() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    acceptance = {
        "schema": "SST-RUBAN-R0154-ACCEPTANCE-v0.3.2",
        "frozen_before_new_optimisation": True,
        "canon": {
            "source": "SST Canon v0.8.36 MAIN",
            "chi_KKT_max": 0.005,
            "eps_Rop_max": 0.0005,
            "edge_ratio_max": 1.02,
            "edge_cv_max": 0.005,
            "gilbert_rop_rad_3_1": 32.743274,
            "rop_definition": "L / Thi_full using full thickness, not MinRad and not a_target",
        },
        "thickness_rule": "Thi_full = min(MinRad/lambda, DCSD/2). MinRad alone is UNRESOLVED and is never Thi_full.",
        "ranking_rule": "S = max(chi/0.005, (R-1)/(1.02-1), CV/0.005)",
        "contact_rule": "CONTACT_FILE_MISSING is not an empty contact set. No KKT PASS without CONTACTS_DETECTED.",
        "certification_objective": "original length gradient only. EqForceOn native residual does not certify.",
        "continuation": "J02-J05 primary mode is CHECKPOINT_CONTINUATION from E03 pilot or E04 smoke hashes.",
        "redistribution_etas": [1, 0.5, 0.25, 0.125, 0.0625],
        "budgets": {"smoke_steps": 100, "smoke_minutes": 2, "pilot_steps": 2000, "pilot_minutes": 10, "full_steps": 15000, "full_minutes": 45},
        "timewarp": "off",
        "stoptime": "integer minutes",
        "hydro": "Protocol C matches full thickness to a*=0.5. Finite ratios are not PASS.",
        "gpu_science": "NOT_EXECUTED unless a real filament kernel runs",
        "pass_requires_execution": True,
    }
    jdump(OUT / "ACCEPTANCE_CRITERIA.json", acceptance)
    (OUT / "docs").mkdir(exist_ok=True)
    (OUT / "docs" / "METHOD.md").write_text(
        "\n".join([
            "# Ruban R0154 research v0.3.2",
            "",
            "Full thickness is min(MinRad/lambda, doubly critical self-distance/2) with lambda = 1.",
            "A MinRad-only number is unresolved and is not stored as Thi_full.",
            "J02-J05 continue from the v0.3.1 E03 pilot or E04 smoke VECT hashes.",
            "Timewarp is left at the ridgerunner default off. StopTime is an integer number of minutes.",
            "EqForceOn adds eqForce before resolveForce. Certification uses the original length gradient.",
            "",
        ]),
        encoding="utf-8",
    )


def _run(module: str) -> None:
    print(f"=== {module} ===", flush=True)
    proc = subprocess.run([str(PYTHON313), "-m", module], cwd=str(ROOT))
    if proc.returncode != 0:
        raise SystemExit(f"{module} exited {proc.returncode}")


def _report() -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(APP07) + os.pathsep + env.get("PYTHONPATH", "")
    env["PATH"] = str(PYTHON313.parent) + os.pathsep + env.get("PATH", "")
    out = OUT / "report_app07"
    if out.exists():
        shutil.rmtree(out)
    cmd = [str(PYTHON313), "-m", "app07.cli", "render", "--contract", str(REPORT_CONTRACT), "--out", str(out)]
    proc = subprocess.run([*cmd, "--engine", "pdflatex"], cwd=str(APP07), env=env)
    if proc.returncode != 0:
        if out.exists():
            shutil.rmtree(out)
        subprocess.run([*cmd, "--engine", "none"], cwd=str(APP07), env=env, check=False)
    bundle = out.parent / f"{out.name}_REPORT_ONLY.zip"
    dest = OUT.parent / "Ruban_R0154_Report_v032_REPORT_ONLY.zip"
    if bundle.is_file():
        shutil.copy2(bundle, dest)
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        Path(str(dest) + ".sha256").write_text(digest + "\n", encoding="utf-8")
        print(f"report zip {dest} {digest}", flush=True)
    pdf = out / "report.pdf"
    print(f"pdf={pdf if pdf.is_file() else 'NOT_PRODUCED'}", flush=True)


def main() -> int:
    os.environ["PATH"] = str(PYTHON313.parent) + os.pathsep + os.environ.get("PATH", "")
    scaffold()
    _run("ruban_research_v032.run_regression")
    _run("ruban_research_v032.run_thickness")
    _run("ruban_research_v032.run_eqforce")
    _run("ruban_research_v032.run_joints")
    _run("ruban_research_v032.run_hydro")
    _run("ruban_research_v032.build_decision")
    print("=== report contract ===", flush=True)
    proc = subprocess.run([str(PYTHON313), str(ROOT / "Outputs_Ruban" / "build_app07_report_contract_v032.py")], cwd=str(ROOT))
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)
    _report()
    _run("ruban_research_v032.build_outputs")
    print("campaign finished", flush=True)
    print("setvars:", ONEAPI_SETVARS, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
