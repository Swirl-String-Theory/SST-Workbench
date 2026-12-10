"""Build outputs zip, COMPLETE zip, sidecars; record implementation hashes."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from ruban_research_v042.hashutil import dump_json, sha256_file
from ruban_research_v042.paths import A088_V042, OUT, PKG, OUTPUTS_RUBAN, ensure_out_dirs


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
    return {"package": "ruban_research_v042", "version": "0.4.2", "files": rows}


def main() -> None:
    ensure_out_dirs()
    dest_pkg = OUT / "ruban_research_v042"
    if dest_pkg.exists():
        shutil.rmtree(dest_pkg)
    shutil.copytree(PKG, dest_pkg, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "_probe_*"))

    impl = package_hashes()
    dump_json(OUT / "manifests" / "implementation_hashes.json", impl)
    A088_V042.mkdir(parents=True, exist_ok=True)
    dump_json(
        A088_V042 / "IMPLEMENTATION_POINTER.json",
        {
            "host": "A002",
            "package": "ruban_research_v042",
            "version": "0.4.2",
            "outputs": "04_tools/A_geometry/4_A002_ridgerunner/Outputs_Ruban/Ruban_R0154_Research_v0.4.2",
            "v040_immutable": True,
            "v041_immutable": True,
            "implementation_hashes": impl,
        },
    )

    outputs_zip = OUTPUTS_RUBAN / "Ruban_R0154_Research_0.4.2_Nondegenerate_Constraint_Enforcement_outputs.zip"
    complete_zip = OUTPUTS_RUBAN / "Ruban_R0154_Research_0.4.2_COMPLETE_inputs_settings_outputs.zip"
    report_zip = OUTPUTS_RUBAN / "Ruban_R0154_Report_v042_REPORT_ONLY.zip"

    with zipfile.ZipFile(outputs_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for sub in ("outputs", "manifests", "ACCEPTANCE_CRITERIA.json", "STATUS.txt", "README.md", "docs"):
            p = OUT / sub
            if p.is_file():
                zf.write(p, arcname=p.name)
            elif p.is_dir():
                for f in p.rglob("*"):
                    if f.is_file():
                        zf.write(f, arcname=str(f.relative_to(OUT)).replace("\\", "/"))

    _zip_dir(OUT, complete_zip, prefix="Ruban_R0154_Research_v0.4.2/")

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
