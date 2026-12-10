"""Render App07 PDF from the frozen v0.3.4 report contract (RENDER_ONLY)."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

from .paths import APP07, OUT, PYTHON313, REPORT_CONTRACT


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    if not REPORT_CONTRACT.is_file():
        raise SystemExit(f"missing report contract: {REPORT_CONTRACT}")
    if not APP07.is_dir():
        raise SystemExit(f"App07 missing: {APP07}")

    out = OUT / "report_app07"
    if out.exists():
        shutil.rmtree(out)
    sibling_zip = out.parent / f"{out.name}_REPORT_ONLY.zip"
    if sibling_zip.is_file():
        sibling_zip.unlink()

    env = os.environ.copy()
    env["PYTHONPATH"] = str(APP07) + os.pathsep + env.get("PYTHONPATH", "")
    env["PATH"] = str(Path(PYTHON313).parent) + os.pathsep + env.get("PATH", "")

    # Validate first.
    val = subprocess.run(
        [str(PYTHON313), "-m", "app07", "validate", "--contract", str(REPORT_CONTRACT)],
        cwd=str(APP07),
        env=env,
        capture_output=True,
        text=True,
    )
    if val.returncode != 0:
        print(val.stdout)
        print(val.stderr)
        raise SystemExit(f"app07 validate failed: {val.returncode}")
    print(val.stdout.strip() or "validate OK", flush=True)

    cmd = [
        str(PYTHON313),
        "-m",
        "app07",
        "render",
        "--contract",
        str(REPORT_CONTRACT),
        "--out",
        str(out),
    ]
    proc = subprocess.run([*cmd, "--engine", "pdflatex"], cwd=str(APP07), env=env)
    if proc.returncode != 0:
        if out.exists():
            shutil.rmtree(out)
        proc = subprocess.run([*cmd, "--engine", "none"], cwd=str(APP07), env=env)
        if proc.returncode != 0:
            raise SystemExit(f"app07 render failed: {proc.returncode}")

    # App07 also writes a sibling REPORT_ONLY zip next to the out dir in some versions;
    # prefer contents of out/.
    parent = OUT.parent
    dest = parent / "Ruban_R0154_Report_v034_REPORT_ONLY.zip"
    bundle = out.parent / f"{out.name}_REPORT_ONLY.zip"
    if bundle.is_file():
        shutil.copy2(bundle, dest)
    elif (out / "report_only.zip").is_file():
        shutil.copy2(out / "report_only.zip", dest)
    else:
        # Build REPORT_ONLY from rendered artifacts.
        import zipfile

        if dest.exists():
            dest.unlink()
        with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in out.rglob("*"):
                if path.is_file():
                    archive.write(path, path.relative_to(out).as_posix())
            archive.write(REPORT_CONTRACT, "report_contract.json")

    digest = _sha(dest)
    Path(str(dest) + ".sha256").write_text(digest + "\n", encoding="utf-8")

    # Mirror under App07 folder for the visualizer, like v033.
    app_root = APP07.parents[0]
    app_dir = app_root / "Ruban_R0154_Report_v034"
    if app_dir.exists():
        shutil.rmtree(app_dir)
    shutil.copytree(out, app_dir)
    shutil.copy2(REPORT_CONTRACT, app_dir / "report_contract.json")
    app_zip = app_root / "Ruban_R0154_Report_v034_REPORT_ONLY.zip"
    shutil.copy2(dest, app_zip)
    Path(str(app_zip) + ".sha256").write_text(digest + "\n", encoding="utf-8")

    # Also keep a copy under research outputs/report.
    report_dir = OUT / "report"
    report_dir.mkdir(parents=True, exist_ok=True)
    pdf = out / "report.pdf"
    if pdf.is_file():
        shutil.copy2(pdf, report_dir / "Ruban_R0154_Report_v034.pdf")
    tex = out / "report.tex"
    if tex.is_file():
        shutil.copy2(tex, report_dir / "Ruban_R0154_Report_v034.tex")

    print(f"report zip {dest} {digest}", flush=True)
    print(f"app07 mirror {app_dir}", flush=True)
    print(f"pdf={'YES' if pdf.is_file() else 'NOT_PRODUCED'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
