#!/usr/bin/env python3
"""Measure full thickness of the analytic Ruban seed and of T05 full."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import load_xyz, parse_vect_points, ruban_trefoil  # noqa: E402
from ruban_research_v031.evidence import jdump  # noqa: E402
from ruban_research_v032.constants import RUBAN_CONTINUOUS_THI_UPPER  # noqa: E402
from ruban_research_v032.full_thickness import compile_native_tool, measure_full_thickness  # noqa: E402
from ruban_research_v032.paths import (  # noqa: E402
    OUT,
    SEED_XYZ,
    T05_FULL_THICKNESS_LOG,
    T05_FULL_VECT,
)


def _public(report: dict) -> dict:
    native = report.get("native")
    if isinstance(native, dict) and len(str(native)) > 4000:
        native = {k: native.get(k) for k in ("available", "thickness", "minrad", "poca", "method", "source")}
    return {
        "Thi_full": report.get("Thi_full"),
        "min_MinRad": report.get("min_MinRad"),
        "min_global_self_distance": report.get("min_global_self_distance"),
        "min_global_self_distance_over_2": report.get("min_global_self_distance_over_2"),
        "limiting": report.get("limiting"),
        "completeness_status": report.get("completeness_status"),
        "method_A_Thi": report.get("method_A_Thi"),
        "method_A_origin": report.get("method_A_origin"),
        "method_B_Thi": report.get("method_B_Thi"),
        "logfile_Thi": report.get("logfile_Thi"),
        "native": native,
        "closest_pair": report.get("closest_pair"),
    }


def main() -> int:
    build = compile_native_tool()
    seed_path_pts = load_xyz(SEED_XYZ) if SEED_XYZ.is_file() else ruban_trefoil(512)
    ruban = measure_full_thickness(seed_path_pts)
    t05 = measure_full_thickness(parse_vect_points(T05_FULL_VECT), native_logfile=T05_FULL_THICKNESS_LOG)
    ruban_ok = ruban.get("Thi_full") is not None and float(ruban["Thi_full"]) <= RUBAN_CONTINUOUS_THI_UPPER * 1.25
    payload = {
        "native_build": {k: build.get(k) for k in ("built", "cached", "returncode", "reason", "exe")},
        "analytic_ruban": _public(ruban),
        "T05_full": _public(t05),
        "continuous_upper_bound": RUBAN_CONTINUOUS_THI_UPPER,
        "ruban_below_loose_continuous_bound": ruban_ok,
        "minrad_was_not_used_as_Thi_full": True,
    }
    jdump(OUT / "audit" / "full_thickness.json", payload)
    print(
        f"Ruban Thi_full={ruban.get('Thi_full')} limit={ruban.get('limiting')} "
        f"T05 Thi_full={t05.get('Thi_full')} status={t05.get('completeness_status')}",
        flush=True,
    )
    return 0 if ruban.get("Thi_full") is not None and t05.get("Thi_full") is not None else 2


if __name__ == "__main__":
    raise SystemExit(main())
