"""Zip v0.3.4 outputs and self-contained COMPLETE archive (with vendor)."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

from .paths import OUT, PKG

PARENT = OUT.parent


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_sidecar(path: Path) -> str:
    digest = sha256_file(path)
    Path(str(path) + ".sha256").write_text(digest + "\n", encoding="utf-8")
    print(f"{path.name} {digest}", flush=True)
    return digest


def _zip_dir(src: Path, dest: Path) -> None:
    if dest.exists():
        dest.unlink()
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in src.rglob("*"):
            if path.is_file() and path.suffix not in {".zip"}:
                archive.write(path, path.relative_to(src.parent).as_posix())


def main() -> int:
    outputs = PARENT / "Ruban_R0154_Ridgerunner_Research_v0.3.4_outputs.zip"
    complete = PARENT / "Ruban_R0154_Ridgerunner_Research_v0.3.4_COMPLETE_inputs_settings_outputs.zip"
    _zip_dir(OUT, outputs)
    write_sidecar(outputs)

    report_zip = PARENT / "Ruban_R0154_Report_v034_REPORT_ONLY.zip"
    if complete.exists():
        complete.unlink()
    with zipfile.ZipFile(complete, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(outputs, outputs.name)
        archive.write(Path(str(outputs) + ".sha256"), outputs.name + ".sha256")
        contract = PARENT / "Ruban_R0154_v0.3.4_report_contract.json"
        if contract.is_file():
            archive.write(contract, contract.name)
        for path in PKG.rglob("*"):
            if "__pycache__" in path.parts:
                continue
            if not path.is_file():
                continue
            # Include vendored Python + native recipes/hashes; include exe for clean-room.
            archive.write(path, Path("ruban_research_v034") / path.relative_to(PKG))
        if report_zip.is_file():
            archive.write(report_zip, report_zip.name)
            side = Path(str(report_zip) + ".sha256")
            if side.is_file():
                archive.write(side, side.name)
    write_sidecar(complete)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
