"""JSON records and gate rows. Does not import v031 minrad."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from .constants import EXEC_EXECUTED, EXEC_INHERITED, GATE_BLOCKED, GATE_PASS


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.floating):
        value = float(obj)
        return value if math.isfinite(value) else None
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    raise TypeError(f"not JSON serialisable: {type(obj)}")


def jdump(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=_json_default) + "\n", encoding="utf-8")


def jload(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path | None) -> str | None:
    if path is None or not Path(path).is_file():
        return None
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_points(pts: np.ndarray) -> str:
    arr = np.ascontiguousarray(pts, dtype=np.float64)
    return hashlib.sha256(arr.tobytes()).hexdigest()


def last_logfile_value(path: Path) -> float | None:
    if not path.is_file():
        return None
    last = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            try:
                last = float(parts[-1])
            except ValueError:
                continue
    return last


def make_gate(
    *,
    gate_id: str,
    description: str,
    scientific_status: str,
    execution_state: str,
    metric: str | None = None,
    definition: str | None = None,
    threshold: Any = None,
    threshold_source: str | None = None,
    measured: Any = None,
    uncertainty: Any = None,
    candidate_id: str | None = None,
    hypothesis: str | None = None,
    evidence_paths: list[str] | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    status = scientific_status
    note = reason
    if status == GATE_PASS and execution_state not in (EXEC_EXECUTED, EXEC_INHERITED):
        status = GATE_BLOCKED
        note = ((note + " | ") if note else "") + "PASS refused because the test was not executed"
    return {
        "id": gate_id,
        "description": description,
        "question": description,
        "candidate_id": candidate_id,
        "hypothesis": hypothesis,
        "metric": metric,
        "definition": definition,
        "threshold": threshold,
        "threshold_source": threshold_source,
        "measured": measured,
        "numerical_uncertainty": uncertainty,
        "scientific_status": status,
        "execution_state": execution_state,
        "evidence_paths": evidence_paths or [],
        "reason": note,
    }
