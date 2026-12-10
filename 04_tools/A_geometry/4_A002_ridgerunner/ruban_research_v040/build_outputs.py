"""Build outputs zip, COMPLETE zip, sidecars; record implementation hashes."""

from __future__ import annotations

import hashlib
import shutil
import zipfile
from pathlib import Path

from ruban_research_v040.hashutil import dump_json, sha256_file
from ruban_research_v040.paths import A002, OUT, PKG, OUTPUTS_RUBAN, ensure_out_dirs


def _zip_dir(src: Path, dest: Path, *, prefix: str = "") -> None:
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(src.rglob("*")):
            if path.is_file():
                arc = prefix + str(path.relative_to(src)).replace("\\", "/")
                zf.write(path, arcname=arc)


def package_hashes() -> dict:
    rows = []
    for path in sorted(PKG.rglob("*.py")):
        rows.append({"path": str(path.relative_to(PKG)).replace("\\", "/"), "sha256": sha256_file(path)})
    return {"package": "ruban_research_v040", "version": "0.4.0", "files": rows}


def main() -> None:
    ensure_out_dirs()
    # Vendor package copy into OUT for COMPLETE
    dest_pkg = OUT / "ruban_research_v040"
    if dest_pkg.exists():
        shutil.rmtree(dest_pkg)
    shutil.copytree(PKG, dest_pkg, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "_probe_*"))

    impl = package_hashes()
    dump_json(OUT / "manifests" / "implementation_hashes.json", impl)
    # Pointer for A088
    a088 = OUT.parents[4] / "01_research" / "A_falsifiers" / "A088_Ruban_Hydrodynamic_Selection_Principle" / "A088-v0.4.0"
    # SST root: A002.parents[2]
    from ruban_research_v040.paths import A088_V040

    dump_json(A088_V040 / "IMPLEMENTATION_POINTER.json", {
        "host": "A002",
        "package": "ruban_research_v040",
        "outputs": str(OUT),
        "implementation_hashes": impl,
    })

    outputs_zip = OUTPUTS_RUBAN / "Ruban_R0154_Research_v0.4.0_Hydrodynamic_Selection_Principle_outputs.zip"
    complete_zip = OUTPUTS_RUBAN / "Ruban_R0154_Research_v0.4.0_COMPLETE_inputs_settings_outputs.zip"
    report_zip = OUTPUTS_RUBAN / "Ruban_R0154_Report_v040_REPORT_ONLY.zip"

    # outputs: measured products
    with zipfile.ZipFile(outputs_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for sub in ("outputs", "manifests", "ACCEPTANCE_CRITERIA.json", "STATUS.txt", "README.md", "docs"):
            p = OUT / sub
            if p.is_file():
                zf.write(p, arcname=p.name)
            elif p.is_dir():
                for f in p.rglob("*"):
                    if f.is_file():
                        zf.write(f, arcname=str(f.relative_to(OUT)).replace("\\", "/"))

    # COMPLETE: entire OUT tree including vendored package + immutable inputs
    _zip_dir(OUT, complete_zip, prefix="Ruban_R0154_Research_v040/")

    # REPORT_ONLY: gates + figures + decision + docs
    with zipfile.ZipFile(report_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in (
            "outputs/gates",
            "outputs/figures",
            "docs",
            "README.md",
            "STATUS.txt",
            "ACCEPTANCE_CRITERIA.json",
        ):
            p = OUT / rel
            if p.is_file():
                zf.write(p, arcname=rel)
            elif p.is_dir():
                for f in p.rglob("*"):
                    if f.is_file():
                        zf.write(f, arcname=str(f.relative_to(OUT)).replace("\\", "/"))

    for z in (outputs_zip, complete_zip, report_zip):
        digest = sha256_file(z)
        Path(str(z) + ".sha256").write_text(digest + "\n", encoding="utf-8")
        print(z.name, digest)


if __name__ == "__main__":
    main()
