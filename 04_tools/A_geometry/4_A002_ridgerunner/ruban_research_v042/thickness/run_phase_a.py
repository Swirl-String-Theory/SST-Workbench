"""Phase A: true thickness regression + RE05 degeneration control registration."""

from __future__ import annotations

import time
from typing import Any

from ruban_research_v042.constants import HIST_THI_POLY_RUBAN, HIST_THI_POLY_T05, STATUS_NEG_DEGEN
from ruban_research_v042.geometry.loaders import resolve_r512_analytic, resolve_t300, sample_polygon
from ruban_research_v042.geometry.ruban_analytics import thickness_upper_bound
from ruban_research_v042.hashutil import dump_json
from ruban_research_v042.paths import OUTPUTS, ensure_out_dirs
from ruban_research_v042.thickness.true_thickness import (
    measure_true_thickness,
    polygonal_thickness_proxy_negative_control,
)


def run() -> dict[str, Any]:
    ensure_out_dirs()
    t0 = time.perf_counter()
    r512 = resolve_r512_analytic()["points"]
    th_r = measure_true_thickness(r512, prefer_native=True)
    try:
        t300 = resolve_t300()["points"]
        th_t = measure_true_thickness(t300, prefer_native=True)
    except Exception as exc:  # noqa: BLE001
        th_t = {"error": str(exc), "Thi_p": None}

    # Degenerate low-B0 control
    degen = sample_polygon(96, R0=1.0, r0=0.08)
    th_d = measure_true_thickness(degen, prefer_native=False)

    proxy_r = polygonal_thickness_proxy_negative_control(r512)
    out = {
        "phase": "A",
        "R512": {
            **{k: v for k, v in th_r.items() if k != "method_b"},
            "method_b": th_r.get("method_b"),
            "historical_Thi_poly": HIST_THI_POLY_RUBAN,
            "proxy_negative_control": proxy_r,
            "proxy_banned_from_feasibility": True,
            "analytical_bound_B0154": thickness_upper_bound(1.0, 0.154),
        },
        "T300": th_t if "error" in th_t else {
            **{k: v for k, v in th_t.items() if k != "method_b"},
            "historical_Thi_poly": HIST_THI_POLY_T05,
        },
        "RE05_geometry_thickness": {
            "status": STATUS_NEG_DEGEN,
            "Thi_p": th_d.get("Thi_p"),
            "MinRad": th_d.get("MinRad"),
            "DCSD": th_d.get("DCSD"),
            "Ng": 96,
            "B0": 0.08,
        },
        "elapsed_s": time.perf_counter() - t0,
    }
    dump_json(OUTPUTS / "thickness" / "phase_a_true_thickness.json", out)
    return out


if __name__ == "__main__":
    print(run()["R512"].get("Thi_p"))
