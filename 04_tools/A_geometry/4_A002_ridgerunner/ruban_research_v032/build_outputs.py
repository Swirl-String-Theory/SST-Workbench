#!/usr/bin/env python3
"""Zip v0.3.2 outputs and the COMPLETE bundle. Writes sha256 sidecars."""

from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_research_v032.paths import OUT  # noqa: E402

PARENT = OUT.parent


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_sidecar(path: Path) -> None:
    digest = sha256_file(path)
    Path(str(path) + ".sha256").write_text(digest + "\n", encoding="utf-8")
    print(f"{path.name} {digest}", flush=True)


def zip_dir(src: Path, dest: Path) -> None:
    if dest.exists():
        dest.unlink()
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in src.rglob("*"):
            if path.is_file() and path.suffix != ".zip":
                archive.write(path, path.relative_to(src.parent).as_posix())


def main() -> int:
    outputs = PARENT / "Ruban_R0154_Ridgerunner_Research_v0.3.2_outputs.zip"
    complete = PARENT / "Ruban_R0154_Ridgerunner_Research_v0.3.2_COMPLETE_inputs_settings_outputs.zip"
    print(f"zipping {OUT}", flush=True)
    zip_dir(OUT, outputs)
    write_sidecar(outputs)
    report_zip = PARENT / "Ruban_R0154_Report_v032_REPORT_ONLY.zip"
    if complete.exists():
        complete.unlink()
    with zipfile.ZipFile(complete, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(outputs, outputs.name)
        archive.write(Path(str(outputs) + ".sha256"), outputs.name + ".sha256")
        contract = PARENT / "Ruban_R0154_v0.3.2_report_contract.json"
        if contract.is_file():
            archive.write(contract, contract.name)
        pkg = ROOT / "ruban_research_v032"
        for path in pkg.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".exe":
                archive.write(path, Path("ruban_research_v032") / path.relative_to(pkg))
        if report_zip.is_file():
            archive.write(report_zip, report_zip.name)
            side = Path(str(report_zip) + ".sha256")
            if side.is_file():
                archive.write(side, side.name)
    write_sidecar(complete)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
