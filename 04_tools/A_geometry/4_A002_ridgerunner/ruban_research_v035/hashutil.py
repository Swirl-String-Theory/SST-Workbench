"""SHA-256 helpers. Deduplicate only on verified full-file digests."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path
from typing import Any


def sha256_file(path: Path, *, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            block = f.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_sidecar(path: Path) -> str | None:
    side = Path(str(path) + ".sha256")
    if not side.is_file():
        return None
    text = side.read_text(encoding="utf-8", errors="replace").strip().split()
    return text[0].lower() if text else None


def write_ingestion_sidecar(path: Path, digest: str, *, label: str = "ingestion") -> Path:
    """Write a *new* ingestion sidecar; never overwrite an original historical sidecar."""
    out = Path(str(path) + f".{label}.sha256")
    out.write_text(digest.lower() + "\n", encoding="utf-8")
    return out


def zip_crc_report(path: Path) -> dict[str, Any]:
    rows = []
    with zipfile.ZipFile(path, "r") as zf:
        for info in zf.infolist():
            rows.append(
                {
                    "filename": info.filename,
                    "file_size": info.file_size,
                    "CRC": info.CRC,
                    "compress_size": info.compress_size,
                }
            )
    return {"archive": str(path), "n_entries": len(rows), "entries": rows}


def content_addressed_name(digest: str, original_name: str) -> str:
    return f"{digest[:16]}_{Path(original_name).name}"


def dump_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
