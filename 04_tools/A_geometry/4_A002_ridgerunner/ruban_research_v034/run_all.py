"""v0.3.4 orchestration: science → STATUS/gates → hash → contract → PDF → zips → clean-room."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

from .paths import OUT, PYTHON313


def _run(mod: str) -> None:
    print(f"=== {mod} ===", flush=True)
    proc = subprocess.run(
        [str(PYTHON313), "-m", mod],
        cwd=str(Path(__file__).resolve().parents[1]),
        check=False,
    )
    if proc.returncode != 0:
        raise SystemExit(f"{mod} failed with {proc.returncode}")


def main() -> int:
    t0 = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    # Track R unit tests first (contracts / redist / fixed-edge).
    proc = subprocess.run(
        [str(PYTHON313), "-m", "unittest", "ruban_research_v034.tests.test_v034_core", "-v"],
        cwd=str(Path(__file__).resolve().parents[1]),
        check=False,
    )
    if proc.returncode != 0:
        raise SystemExit("unit tests failed")

    _run("ruban_research_v034.run_eqmult_finish")
    _run("ruban_research_v034.run_geometry_matrix")
    _run("ruban_research_v034.run_hydro_completion")
    _run("ruban_research_v034.build_decision")
    _run("build_app07_report_contract_v034")
    _run("ruban_research_v034.render_report")
    _run("ruban_research_v034.build_outputs")
    _run("ruban_research_v034.run_cleanroom")
    # Rebuild decision after clean-room evidence exists.
    _run("ruban_research_v034.build_decision")
    _run("build_app07_report_contract_v034")
    _run("ruban_research_v034.build_outputs")
    print(f"v0.3.4 complete in {time.perf_counter() - t0:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
