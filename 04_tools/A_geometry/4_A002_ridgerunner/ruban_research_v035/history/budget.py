"""Persistent resumable budgets for historical and geometry campaigns."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ruban_research_v035.constants import (
    BUDGET_GEOMETRY_N600_S,
    BUDGET_GEOMETRY_TOTAL_S,
    BUDGET_HIST_DETERMINISTIC_S,
    BUDGET_HIST_NATIVE_REPLAY_S,
)
from ruban_research_v035.hashutil import dump_json
from ruban_research_v035.paths import MANIFESTS, ensure_out_dirs

LEDGER = "budget_ledger.json"


def _path() -> Path:
    ensure_out_dirs()
    return MANIFESTS / LEDGER


def default_ledger() -> dict[str, Any]:
    return {
        "budgets_s": {
            "historical_deterministic": BUDGET_HIST_DETERMINISTIC_S,
            "historical_native_replay": BUDGET_HIST_NATIVE_REPLAY_S,
            "geometry_total": BUDGET_GEOMETRY_TOTAL_S,
            "geometry_n600_reserved": BUDGET_GEOMETRY_N600_S,
        },
        "consumed_s": {
            "historical_deterministic": 0.0,
            "historical_native_replay": 0.0,
            "geometry_n300": 0.0,
            "geometry_n600": 0.0,
            "geometry_f07": 0.0,
        },
        "additional_budgets": [],
        "tasks": {},
        "policy": (
            "Native replay budget is a default allocation, not a guarantee. "
            "Partial replay preserves progress. Resume continues verified state. "
            "Incomplete historical replay must not block geometry when local inputs are valid."
        ),
    }


def load_ledger() -> dict[str, Any]:
    p = _path()
    if not p.is_file():
        doc = default_ledger()
        dump_json(p, doc)
        return doc
    return json.loads(p.read_text(encoding="utf-8"))


def save_ledger(doc: dict[str, Any]) -> None:
    dump_json(_path(), doc)


def remaining(bucket: str) -> float:
    doc = load_ledger()
    total = float(doc["budgets_s"].get(bucket, 0.0))
    # Map reserved N600
    if bucket == "geometry_n600_reserved":
        used = float(doc["consumed_s"].get("geometry_n600", 0.0))
        return max(0.0, total - used)
    if bucket == "geometry_total":
        used = (
            float(doc["consumed_s"].get("geometry_n300", 0.0))
            + float(doc["consumed_s"].get("geometry_n600", 0.0))
            + float(doc["consumed_s"].get("geometry_f07", 0.0))
        )
        return max(0.0, total - used)
    used = float(doc["consumed_s"].get(bucket, 0.0))
    return max(0.0, total - used)


def mark_task(task_id: str, *, status: str, bucket: str | None = None, seconds: float = 0.0, meta: dict | None = None) -> None:
    doc = load_ledger()
    entry = doc["tasks"].setdefault(task_id, {"status": "NOT_EXECUTED", "elapsed_s": 0.0})
    entry["status"] = status
    entry["elapsed_s"] = float(entry.get("elapsed_s", 0.0)) + float(seconds)
    entry["updated_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if meta:
        entry.update(meta)
    if bucket and seconds:
        key = {
            "historical_deterministic": "historical_deterministic",
            "historical_native_replay": "historical_native_replay",
            "geometry_n300": "geometry_n300",
            "geometry_n600": "geometry_n600",
            "geometry_f07": "geometry_f07",
        }.get(bucket, bucket)
        doc["consumed_s"][key] = float(doc["consumed_s"].get(key, 0.0)) + float(seconds)
    save_ledger(doc)


class BudgetTimer:
    def __init__(self, task_id: str, bucket: str):
        self.task_id = task_id
        self.bucket = bucket
        self.t0 = 0.0

    def __enter__(self) -> "BudgetTimer":
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        dt = time.perf_counter() - self.t0
        status = "FAILED" if exc else "COMPLETED"
        mark_task(self.task_id, status=status, bucket=self.bucket, seconds=dt)


def preflight_native_replay(registered_estimates_s: list[float]) -> dict[str, Any]:
    total_need = float(sum(registered_estimates_s))
    rem = remaining("historical_native_replay")
    return {
        "registered_cumulative_s": total_need,
        "budget_remaining_s": rem,
        "fits_in_default_budget": total_need <= rem + 1e-9,
        "note": "Partial replay allowed; does not block geometry decision.",
    }
