"""Ingest and verify historical archives by full-file SHA-256 only."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from ruban_research_v035.hashutil import (
    content_addressed_name,
    dump_json,
    read_sidecar,
    sha256_file,
    write_ingestion_sidecar,
    zip_crc_report,
)
from ruban_research_v035.paths import (
    APP07_SRC,
    OUTPUTS_RUBAN,
    SEED_CANDIDATES,
    SOURCE_ARCHIVES,
    ensure_out_dirs,
)


def _archive_specs() -> list[dict[str, Any]]:
    oroot = OUTPUTS_RUBAN
    app07 = APP07_SRC.parent if APP07_SRC.name.startswith("app_07") else APP07_SRC
    # App07 parent holds Report folders/zips.
    app07_root = APP07_SRC.parents[0]
    specs: list[dict[str, Any]] = []

    for cand in SEED_CANDIDATES:
        if cand.is_file():
            specs.append(
                {
                    "logical_id": "seed_v010",
                    "version": "v0.1.0",
                    "kind": "seed_zip",
                    "source_path": cand,
                    "required": True,
                }
            )
            break
    else:
        specs.append(
            {
                "logical_id": "seed_v010",
                "version": "v0.1.0",
                "kind": "seed_zip",
                "source_path": None,
                "required": True,
                "status": "BLOCKED_MISSING_INPUT",
            }
        )

    for ver, name in [
        ("v0.2.0", "Ruban_R0154_v0.2.0_COMPLETE_inputs_settings_outputs.zip"),
        ("v0.2.1", "Ruban_R0154_v0.2.1_COMPLETE_inputs_settings_outputs.zip"),
        ("v0.2.2", "Ruban_R0154_v0.2.2_COMPLETE_inputs_settings_outputs.zip"),
        ("v0.2.3", "Ruban_R0154_v0.2.3_COMPLETE_inputs_settings_outputs.zip"),
    ]:
        specs.append(
            {
                "logical_id": f"complete_{ver}",
                "version": ver,
                "kind": "complete",
                "source_path": oroot / name,
                "required": True,
            }
        )

    specs.append(
        {
            "logical_id": "cert_v020_outputs",
            "version": "v0.2.0",
            "kind": "certification_outputs",
            "source_path": oroot / "Ruban_R0154_Ridgerunner_Certification_v0.2.0_outputs.zip",
            "required": True,
        }
    )

    for ver in ("v0.3.0", "v0.3.1", "v0.3.2", "v0.3.3", "v0.3.4"):
        tag = ver.replace(".", "")
        base = f"Ruban_R0154_Ridgerunner_Research_{ver}"
        specs.append(
            {
                "logical_id": f"complete_{ver}",
                "version": ver,
                "kind": "complete",
                "source_path": oroot / f"{base}_COMPLETE_inputs_settings_outputs.zip",
                "required": True,
            }
        )
        specs.append(
            {
                "logical_id": f"outputs_{ver}",
                "version": ver,
                "kind": "outputs",
                "source_path": oroot / f"{base}_outputs.zip",
                "required": True,
            }
        )

    for tag in ("v020", "v021", "v022", "v023", "v030", "v031", "v032", "v033", "v034"):
        z = app07_root / f"Ruban_R0154_Report_{tag}_REPORT_ONLY.zip"
        z2 = oroot / f"Ruban_R0154_Report_{tag}_REPORT_ONLY.zip"
        path = z if z.is_file() else z2 if z2.is_file() else None
        specs.append(
            {
                "logical_id": f"report_{tag}",
                "version": tag,
                "kind": "report_only",
                "source_path": path,
                "required": True,
            }
        )
        c = oroot / f"Ruban_R0154_{tag.replace('v0', 'v0.')}_report_contract.json"
        # contracts use dotted forms
    for dotted in (
        "v0.2.0",
        "v0.2.1",
        "v0.2.2",
        "v0.2.3",
        "v0.3.0",
        "v0.3.1",
        "v0.3.2",
        "v0.3.3",
        "v0.3.4",
    ):
        cpath = oroot / f"Ruban_R0154_{dotted}_report_contract.json"
        specs.append(
            {
                "logical_id": f"contract_{dotted}",
                "version": dotted,
                "kind": "report_contract",
                "source_path": cpath if cpath.is_file() else None,
                "required": False,
            }
        )

    # Explicit gaps
    for ver in ("v0.2.0", "v0.2.1", "v0.2.2", "v0.2.3"):
        specs.append(
            {
                "logical_id": f"outputs_{ver}_missing",
                "version": ver,
                "kind": "outputs",
                "source_path": None,
                "required": False,
                "status": "BLOCKED_MISSING_INPUT",
                "note": "No separate v0.2.x *_outputs.zip; COMPLETE only.",
            }
        )
    specs.append(
        {
            "logical_id": "cert_v020_complete_missing",
            "version": "v0.2.0",
            "kind": "complete",
            "source_path": None,
            "required": False,
            "status": "BLOCKED_MISSING_INPUT",
            "note": "Certification COMPLETE zip not present; outputs zip + live folder only.",
        }
    )
    return specs


def ingest_corpus(*, force: bool = False) -> dict[str, Any]:
    """Copy sources into content-addressed store; dedupe only on matching SHA-256."""
    ensure_out_dirs()
    by_digest: dict[str, dict[str, Any]] = {}
    records: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []

    for spec in _archive_specs():
        src: Path | None = spec.get("source_path")
        rec: dict[str, Any] = {
            "logical_id": spec["logical_id"],
            "version": spec["version"],
            "kind": spec["kind"],
            "required": bool(spec.get("required")),
            "original_path": str(src) if src else None,
            "hash_classes": {},
        }
        if spec.get("status"):
            rec["status"] = spec["status"]
            rec["note"] = spec.get("note")
            findings.append(
                {
                    "finding": "missing_archive",
                    "logical_id": spec["logical_id"],
                    "note": spec.get("note"),
                }
            )
            records.append(rec)
            continue
        if src is None or not Path(src).is_file():
            rec["status"] = "BLOCKED_MISSING_INPUT"
            findings.append({"finding": "missing_archive", "logical_id": spec["logical_id"]})
            records.append(rec)
            continue

        src = Path(src)
        ingestion = sha256_file(src)
        sidecar = read_sidecar(src)
        rec["hash_classes"]["ingestion_sha256"] = ingestion
        rec["hash_classes"]["original_sidecar_sha256"] = sidecar
        if sidecar is not None and sidecar != ingestion:
            findings.append(
                {
                    "finding": "sidecar_mismatch",
                    "logical_id": spec["logical_id"],
                    "sidecar": sidecar,
                    "ingestion": ingestion,
                    "note": "Preserved as audit finding; original archive untouched.",
                }
            )
            rec["sidecar_match"] = False
        elif sidecar is None:
            rec["sidecar_match"] = None
            findings.append(
                {
                    "finding": "no_historical_sidecar",
                    "logical_id": spec["logical_id"],
                    "ingestion": ingestion,
                }
            )
        else:
            rec["sidecar_match"] = True

        if src.suffix.lower() == ".zip":
            try:
                rec["zip_crc"] = {
                    "n_entries": zip_crc_report(src)["n_entries"],
                    "ok": True,
                }
            except Exception as exc:  # noqa: BLE001
                rec["zip_crc"] = {"ok": False, "error": str(exc)}
                findings.append({"finding": "zip_crc_failed", "logical_id": spec["logical_id"], "error": str(exc)})

        dest_name = content_addressed_name(ingestion, src.name)
        dest = SOURCE_ARCHIVES / dest_name
        if ingestion in by_digest:
            # Verified byte-identical: record alias, do not duplicate bytes.
            rec["status"] = "DEDUPLICATED_BYTE_IDENTICAL"
            rec["stored_as"] = by_digest[ingestion]["stored_path"]
            rec["identical_to"] = by_digest[ingestion]["logical_id"]
            by_digest[ingestion]["aliases"].append(spec["logical_id"])
        else:
            if force or not dest.is_file():
                shutil.copy2(src, dest)
            # Verify copy
            copy_digest = sha256_file(dest)
            if copy_digest != ingestion:
                raise RuntimeError(f"copy digest mismatch for {src}")
            write_ingestion_sidecar(dest, ingestion)
            rec["status"] = "INGESTED"
            rec["stored_as"] = str(dest)
            by_digest[ingestion] = {
                "logical_id": spec["logical_id"],
                "stored_path": str(dest),
                "aliases": [],
            }
        records.append(rec)

    # Explicit check: v0.3.0 COMPLETE vs outputs — only mark identical if SHA matches.
    c30 = next((r for r in records if r["logical_id"] == "complete_v0.3.0"), None)
    o30 = next((r for r in records if r["logical_id"] == "outputs_v0.3.0"), None)
    if c30 and o30 and c30.get("hash_classes", {}).get("ingestion_sha256"):
        same = c30["hash_classes"]["ingestion_sha256"] == o30["hash_classes"].get("ingestion_sha256")
        findings.append(
            {
                "finding": "v030_complete_vs_outputs",
                "byte_identical": same,
                "complete_sha256": c30["hash_classes"]["ingestion_sha256"],
                "outputs_sha256": o30["hash_classes"].get("ingestion_sha256"),
                "note": "Identity asserted only after SHA verification, not from equal file sizes.",
            }
        )

    manifest = {
        "campaign": "Ruban_R0154_Ridgerunner_Research_v0.3.5",
        "hash_policy": "Deduplicate only verified full-file SHA-256. Never modify originals.",
        "hash_classes_defined": [
            "original_sidecar_sha256",
            "ingestion_sha256",
            "internal_manifest_sha256",
            "recomputed_output_sha256",
        ],
        "n_records": len(records),
        "n_unique_blobs": len(by_digest),
        "records": records,
        "findings": findings,
        "content_addressed_index": {
            d: {"primary": v["logical_id"], "aliases": v["aliases"], "path": v["stored_path"]}
            for d, v in by_digest.items()
        },
    }
    dump_json(SOURCE_ARCHIVES.parent / "source_manifest.json", manifest)
    dump_json(SOURCE_ARCHIVES.parent / "history_discrepancies.json", {"findings": findings})
    return manifest


def main() -> int:
    m = ingest_corpus()
    print(f"ingested records={m['n_records']} unique_blobs={m['n_unique_blobs']} findings={len(m['findings'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
