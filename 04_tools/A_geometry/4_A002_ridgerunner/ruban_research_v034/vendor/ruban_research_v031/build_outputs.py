"""Zip research outputs + COMPLETE bundle; write sha256 sidecars."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

from .paths import A002, OUT


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def zip_dir(src: Path, dest: Path, *, exclude_names: set[str] | None = None) -> None:
    exclude_names = exclude_names or set()
    if dest.exists():
        dest.unlink()
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(src.rglob("*")):
            if p.is_dir():
                continue
            if p.name in exclude_names:
                continue
            # skip nested huge rr working trees of intermediate dumps if any
            rel = p.relative_to(src)
            zf.write(p, arcname=str(Path(src.name) / rel))


def write_sidecar(path: Path) -> Path:
    digest = sha256_file(path)
    side = Path(str(path) + ".sha256")
    side.write_text(f"{digest}  {path.name}\n", encoding="utf-8")
    return side


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    parent = OUT.parent
    out_zip = parent / "Ruban_R0154_Ridgerunner_Research_v0.3.1_outputs.zip"
    complete_zip = (
        parent / "Ruban_R0154_Ridgerunner_Research_v0.3.1_COMPLETE_inputs_settings_outputs.zip"
    )

    print(f"zipping {OUT} -> {out_zip}")
    zip_dir(OUT, out_zip)
    write_sidecar(out_zip)
    print(f"sha256 {out_zip.name}: {sha256_file(out_zip)}")

    # COMPLETE: include outputs zip + key source packages hashes references
    if complete_zip.exists():
        complete_zip.unlink()
    with zipfile.ZipFile(complete_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(out_zip, arcname=out_zip.name)
        zf.write(Path(str(out_zip) + ".sha256"), arcname=out_zip.name + ".sha256")
        # include report contract if present
        contract = parent / "Ruban_R0154_v0.3.1_report_contract.json"
        if contract.is_file():
            zf.write(contract, arcname=contract.name)
        # include source package (code only)
        src = A002 / "ruban_research_v031"
        for p in sorted(src.rglob("*")):
            if p.is_dir():
                continue
            if "__pycache__" in p.parts or p.suffix == ".pyc":
                continue
            zf.write(p, arcname=str(Path("ruban_research_v031") / p.relative_to(src)))
        # provenance pointer file
        zf.writestr(
            "COMPLETE_README.txt",
            (
                "Ruban_R0154_Ridgerunner_Research_v0.3.1 COMPLETE bundle\n"
                "Contains: outputs zip + sha256, report contract, ruban_research_v031 source.\n"
                "Historical immutable parents remain in Outputs_Ruban as separate archives.\n"
            ),
        )
    write_sidecar(complete_zip)
    print(f"wrote {complete_zip}")
    print(f"sha256 {complete_zip.name}: {sha256_file(complete_zip)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
