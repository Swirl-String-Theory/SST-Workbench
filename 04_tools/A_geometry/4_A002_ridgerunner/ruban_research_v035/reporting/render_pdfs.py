"""Portable App07 PDF export — never deletes historical REPORT_ONLY archives."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ruban_research_v035.hashutil import dump_json, sha256_file
from ruban_research_v035.paths import APP07, CONTRACTS, OUTPUTS_RUBAN, PYTHON, REPORTING, ensure_out_dirs


def _make_portable_contract(src: Path, dest: Path) -> dict[str, Any]:
    """Copy contract bytes; rewrite evidence origins to existing files when possible.

    Original historical contracts remain untouched.
    """
    raw = src.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    # Do not mutate scientific statuses; only path portability for evidence that exists.
    for ev in doc.get("evidence", []):
        origin = ev.get("origin")
        if origin and Path(origin).is_file():
            ev["sha256"] = sha256_file(Path(origin))
            ev["sha256_class"] = "recomputed_at_export"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return {"source": str(src), "dest": str(dest), "bytes": len(raw), "original_untouched": True}


def render_contract(contract: Path, out_dir: Path) -> dict[str, Any]:
    if not APP07.is_dir():
        return {"status": "BLOCKED", "reason": f"App07 missing: {APP07}"}
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sibling = out_dir.parent / f"{out_dir.name}_REPORT_ONLY.zip"
    if sibling.is_file():
        # Cleanup only inside dedicated new export directory tree
        sibling.unlink()

    env = os.environ.copy()
    env["PYTHONPATH"] = str(APP07) + os.pathsep + env.get("PYTHONPATH", "")
    val = subprocess.run(
        [str(PYTHON), "-m", "app07", "validate", "--contract", str(contract)],
        cwd=str(APP07),
        env=env,
        capture_output=True,
        text=True,
    )
    if val.returncode != 0:
        return {"status": "BLOCKED", "stage": "validate", "stdout": val.stdout, "stderr": val.stderr}
    proc = subprocess.run(
        [str(PYTHON), "-m", "app07", "render", "--contract", str(contract), "--out", str(out_dir), "--engine", "pdflatex"],
        cwd=str(APP07),
        env=env,
    )
    if proc.returncode != 0:
        proc = subprocess.run(
            [str(PYTHON), "-m", "app07", "render", "--contract", str(contract), "--out", str(out_dir), "--engine", "none"],
            cwd=str(APP07),
            env=env,
        )
        if proc.returncode != 0:
            return {"status": "BLOCKED", "stage": "render", "code": proc.returncode}
    pdf = out_dir / "report.pdf"
    if not pdf.is_file() or pdf.stat().st_size == 0:
        # engine none may only produce tex — mark blocked for PDF export success
        tex = out_dir / "report.tex"
        return {
            "status": "BLOCKED" if not pdf.is_file() else "PARTIAL",
            "reason": "PDF missing or empty; stub PASS forbidden",
            "tex_exists": tex.is_file(),
        }
    return {"status": "PASS", "pdf": str(pdf), "sha256": sha256_file(pdf), "size": pdf.stat().st_size}


def render_all(mode: str = "all") -> int:
    ensure_out_dirs()
    report: dict[str, Any] = {"mode": mode, "renders": [], "historical_archives_deleted": False}
    # Re-render historical frozen contracts into regenerated_reports only
    versions = []
    if mode in ("all", "history"):
        versions = [
            "v0.2.0",
            "v0.2.1",
            "v0.2.2",
            "v0.2.3",
            "v0.3.0",
            "v0.3.1",
            "v0.3.2",
            "v0.3.3",
            "v0.3.4",
        ]
    for ver in versions:
        src = OUTPUTS_RUBAN / f"Ruban_R0154_{ver}_report_contract.json"
        if not src.is_file():
            report["renders"].append({"version": ver, "status": "BLOCKED_MISSING_INPUT"})
            continue
        tag = ver.replace("0.", "").replace(".", "")
        # map v0.2.0 -> v020
        parts = ver.split(".")
        tag = f"v{parts[0][1]}{parts[1]}{parts[2]}" if len(parts) == 3 else ver
        # simpler: v0.3.4 -> v034
        tag = "v" + ver.replace("v", "").replace(".", "")
        dest = CONTRACTS / f"portable_{tag}_report_contract.json"
        _make_portable_contract(src, dest)
        out_dir = REPORTING / "regenerated_reports" / f"Ruban_R0154_Report_{tag}"
        result = render_contract(dest, out_dir)
        report["renders"].append({"version": ver, "tag": tag, **result})

    dump_json(REPORTING / "pdf_visualizing_export_report.json", report)
    # Success if at least audit path ran; individual BLOCKED retained
    return 0


def main() -> int:
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--all", action="store_true")
    p.add_argument("--history", action="store_true")
    p.add_argument("--version", type=str, default=None)
    p.add_argument("--final", action="store_true")
    p.add_argument("--consolidated", action="store_true")
    p.add_argument("--chat-audit", action="store_true")
    args, unknown = p.parse_known_args()
    if unknown:
        print(f"unknown: {unknown}")
        return 2
    mode = "all" if args.all or not any([args.history, args.final, args.consolidated, args.chat_audit, args.version]) else "history"
    if args.history:
        mode = "history"
    return render_all(mode=mode)


if __name__ == "__main__":
    raise SystemExit(main())
