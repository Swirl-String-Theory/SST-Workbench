"""A088-v0.4.2 campaign orchestrator: P0 → A → B → C → D/E → F → G/H → report."""

from __future__ import annotations

import time
import traceback
from typing import Any

from ruban_research_v042.contracts.auditor import run_negative_controls
from ruban_research_v042.hashutil import dump_json
from ruban_research_v042.paths import OUT, OUTPUTS, ensure_out_dirs


def _safe(name: str, fn) -> dict[str, Any]:
    t0 = time.perf_counter()
    try:
        result = fn()
        return {"name": name, "status": "OK", "elapsed_s": time.perf_counter() - t0, "result_keys": list(result)[:20] if isinstance(result, dict) else type(result).__name__}
    except Exception as exc:  # noqa: BLE001
        return {
            "name": name,
            "status": "ERROR",
            "elapsed_s": time.perf_counter() - t0,
            "error": str(exc),
            "traceback": traceback.format_exc()[-2000:],
        }


def main() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    log: list[dict[str, Any]] = []

    # P0
    p0 = run_negative_controls()
    log.append({"name": "P0", "status": p0["overall"], "block_RE": p0["block_production_RE"]})
    if p0["overall"] != "PASS":
        dump_json(OUTPUTS / "gates" / "campaign_log.json", {"log": log, "aborted": True})
        raise SystemExit("P0 FAIL — aborting campaign")

    from ruban_research_v042.thickness.run_phase_a import run as run_a
    from ruban_research_v042.hamiltonian.validate_nabla_K import run as run_b
    from ruban_research_v042.equilibrium.nondegenerate_scans import run as run_c
    from ruban_research_v042.equilibrium.deterministic_search import run as run_de
    from ruban_research_v042.dynamics.evolve import run as run_f
    from ruban_research_v042.backend.probe_gpu_euler import run as run_gh
    from ruban_research_v042.reporting.build_gates_v042 import run as run_gates
    from ruban_research_v042.reporting.make_figures_v042 import run as run_figs

    log.append(_safe("A_thickness", run_a))
    log.append(_safe("B_nabla_K", run_b))
    log.append(_safe("C_extended_scans", run_c))
    log.append(_safe("DE_trust_constr_RE06", run_de))
    log.append(_safe("F_DYN_A", run_f))
    log.append(_safe("GH_gpu_euler", run_gh))
    log.append(_safe("gates", run_gates))
    log.append(_safe("figures", run_figs))

    summary = {
        "version": "0.4.2",
        "elapsed_s": time.perf_counter() - t0,
        "log": log,
        "status": "COMPLETED_PARTIAL" if any(x.get("status") == "ERROR" for x in log) else "COMPLETED",
    }
    dump_json(OUTPUTS / "gates" / "campaign_log.json", summary)
    (OUT / "STATUS.txt").write_text(summary["status"] + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(main())
