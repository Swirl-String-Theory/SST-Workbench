"""run_history.cmd Python orchestrator — recomputes; does not merely copy JSON results."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

from ruban_research_v035.hashutil import dump_json
from ruban_research_v035.history import budget as budget_mod
from ruban_research_v035.history.claim_registry import write_frozen_registry
from ruban_research_v035.history.corpus import ingest_corpus
from ruban_research_v035.history.seed_analytic import run_seed_reproduction
from ruban_research_v035.paths import MANIFESTS, OUTPUTS, ensure_out_dirs


def _help_text() -> str:
    return """Ruban R0154 v0.3.5 historical reproduction

Usage:
  run_history.cmd
  run_history.cmd --audit-only
  run_history.cmd --full
  run_history.cmd --version v0.2.2
  run_history.cmd --version v0.3.4
  run_history.cmd --from v0.2.0 --to v0.3.4
  run_history.cmd --chat-audit
  run_history.cmd --pdf-only
  run_history.cmd --resume
  run_history.cmd --no-cache
  run_history.cmd --help

Unknown arguments produce a nonzero exit code.
"""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="run_history", description=_help_text(), add_help=False)
    p.add_argument("--help", "-h", action="store_true")
    p.add_argument("--audit-only", action="store_true")
    p.add_argument("--full", action="store_true")
    p.add_argument("--version", type=str, default=None)
    p.add_argument("--from", dest="from_ver", type=str, default=None)
    p.add_argument("--to", dest="to_ver", type=str, default=None)
    p.add_argument("--chat-audit", action="store_true")
    p.add_argument("--pdf-only", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--no-cache", action="store_true")
    args, unknown = p.parse_known_args(argv)
    if unknown:
        print(f"ERROR: unknown arguments: {unknown}", file=sys.stderr)
        print(_help_text())
        raise SystemExit(2)
    if args.help:
        print(_help_text())
        raise SystemExit(0)
    return args


def _ledger_append(task: dict[str, Any]) -> None:
    ensure_out_dirs()
    path = MANIFESTS / "history_execution_ledger.json"
    if path.is_file():
        doc = json.loads(path.read_text(encoding="utf-8"))
    else:
        doc = {"tasks": []}
    doc["tasks"].append(task)
    dump_json(path, doc)


def run_audit_only() -> dict[str, Any]:
    t0 = time.perf_counter()
    with budget_mod.BudgetTimer("corpus_ingest", "historical_deterministic"):
        corpus = ingest_corpus()
    write_frozen_registry()
    summary = {
        "mode": "audit-only",
        "label": "inherited evidence — not recomputed",
        "corpus_records": corpus["n_records"],
        "unique_blobs": corpus["n_unique_blobs"],
        "findings": len(corpus["findings"]),
        "elapsed_s": time.perf_counter() - t0,
    }
    dump_json(OUTPUTS / "history_verified" / "audit_only_summary.json", summary)
    _ledger_append(
        {
            "task_id": "audit_only",
            "execution_mode": "audit-only",
            "exit_code": 0,
            "elapsed_s": summary["elapsed_s"],
            "evidence_paths": [str(OUTPUTS / "history_verified" / "audit_only_summary.json")],
        }
    )
    return summary


def run_chat_audit() -> dict[str, Any]:
    from ruban_research_v035.independent_audit.run_chat_audit import run as chat_run

    with budget_mod.BudgetTimer("chat_audit", "historical_deterministic"):
        return chat_run()


def run_default(*, no_cache: bool = False, resume: bool = False) -> dict[str, Any]:
    ensure_out_dirs()
    write_frozen_registry()
    results: dict[str, Any] = {"mode": "default", "no_cache": no_cache, "resume": resume, "steps": {}}

    # 1-2 corpus
    with budget_mod.BudgetTimer("corpus_ingest", "historical_deterministic"):
        results["steps"]["corpus"] = {
            "n_records": ingest_corpus(force=no_cache)["n_records"],
        }

    # 3-4 seed + geometry diagnostics
    with budget_mod.BudgetTimer("seed_reproduction", "historical_deterministic"):
        results["steps"]["seed"] = run_seed_reproduction()

    # 5-8 chat audit / KKT hooks
    try:
        results["steps"]["chat_audit"] = run_chat_audit()
    except Exception as exc:  # noqa: BLE001
        results["steps"]["chat_audit"] = {"status": "FAILED", "error": str(exc)}

    # G06 reconstruction (geometry local; does not consume hist native budget)
    try:
        from ruban_research_v035.geometry.g06_historical_adapter import (
            feasibility_scale_reconstructed,
            reconstruct_g06_alpha,
        )

        with budget_mod.BudgetTimer("g06_recon", "geometry_n300"):
            results["steps"]["g06"] = reconstruct_g06_alpha(0.0625)
            results["steps"]["g06_feas"] = feasibility_scale_reconstructed()
    except Exception as exc:  # noqa: BLE001
        results["steps"]["g06"] = {"status": "FAILED", "error": str(exc)}

    dump_json(OUTPUTS / "history_recomputed" / "history_reproduction_report.json", results)
    _ledger_append({"task_id": "default_pipeline", "execution_mode": "default", "exit_code": 0, "summary_keys": list(results["steps"])})
    return results


def run_full_native() -> dict[str, Any]:
    """Registered historical native replay only; resumable; separate budget."""
    # Placeholder estimates for registered experiments — refined as registry grows.
    estimates = [600.0]  # minimal probe; expand from experiment_registry
    pre = budget_mod.preflight_native_replay(estimates)
    dump_json(MANIFESTS / "native_replay_preflight.json", pre)
    if budget_mod.remaining("historical_native_replay") <= 0:
        return {"status": "BLOCKED", "reason": "native_replay_budget_exhausted", "preflight": pre}
    # Do not invent unregistered historical tests.
    report = {
        "status": "PARTIAL_REPRODUCTION",
        "preflight": pre,
        "executed": [],
        "remaining_tasks": ["expand_from_historical_experiment_registry"],
        "note": "Partial replay must not be promoted to complete. Geometry decision not blocked.",
    }
    dump_json(OUTPUTS / "history_native_replay" / "native_replay_report.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    ensure_out_dirs()
    budget_mod.load_ledger()

    if args.pdf_only:
        from ruban_research_v035.reporting.render_pdfs import render_all

        return render_all(mode="history")

    if args.audit_only:
        run_audit_only()
        return 0
    if args.chat_audit:
        run_chat_audit()
        return 0
    if args.full:
        run_default(no_cache=args.no_cache, resume=args.resume)
        run_full_native()
        return 0
    # version filters currently select default pipeline (registry filtering later)
    run_default(no_cache=args.no_cache, resume=args.resume)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
