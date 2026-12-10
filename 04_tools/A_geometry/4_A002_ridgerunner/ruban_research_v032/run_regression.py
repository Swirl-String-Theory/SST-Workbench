#!/usr/bin/env python3
"""Reproduce the v0.3.1 complete-chi regression on T05 full."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import parse_vect_points  # noqa: E402
from ruban_research_v030.struts import parse_struts_file_fractional  # noqa: E402
from ruban_research_v031.complete_kkt import evaluate_complete_kkt  # noqa: E402
from ruban_research_v031.minrad import verify_minrad_gradient  # noqa: E402
from ruban_research_v031.evidence import jdump, last_logfile_value  # noqa: E402
from ruban_research_v032.constants import (  # noqa: E402
    HIST_CHI_COMPLETE_T05_FULL,
    HIST_CHI_STRUT_ONLY_T05_FULL,
    INDEPENDENT_NATIVE_ABS_DIFF_MAX,
)
from ruban_research_v032.paths import OUT, T05_FULL_STRUTS, T05_FULL_VECT  # noqa: E402


def main() -> int:
    pts = parse_vect_points(T05_FULL_VECT)
    data = parse_struts_file_fractional(T05_FULL_STRUTS)
    native = last_logfile_value(T05_FULL_VECT.parent / "logfiles" / "residual.dat")
    rep = evaluate_complete_kkt(pts, data, native_residual=native)
    diff = abs(rep["chi_complete"] - HIST_CHI_COMPLETE_T05_FULL)
    ok = diff <= 1e-9
    payload = {
        "candidate": "T05_full",
        "chi_complete": rep["chi_complete"],
        "chi_strut_only": rep["chi_strut_only"],
        "native_residual": native,
        "abs_diff_vs_native": rep["abs_diff_complete_vs_native"],
        "historical_chi_complete": HIST_CHI_COMPLETE_T05_FULL,
        "historical_chi_strut_only": HIST_CHI_STRUT_ONLY_T05_FULL,
        "abs_diff_vs_historical_chi": diff,
        "reproduces_historical_chi": ok,
        "n_kinks_modelled": rep["n_kinks_modelled"],
        "n_struts": rep["n_struts"],
        "native_agreement_tol": INDEPENDENT_NATIVE_ABS_DIFF_MAX,
        "objective": "original_length",
    }
    gradients = [verify_minrad_gradient(pts, vertex, branch) for vertex, branch in ((64, "minus"), (65, "plus"), (10, "minus"))]
    jdump(OUT / "audit" / "minrad_gradient_spotcheck.json", {"checks": gradients, "all_ok": all(row["ok"] for row in gradients)})
    jdump(OUT / "audit" / "kkt_regression_t05.json", payload)
    print(
        f"chi_complete={rep['chi_complete']:.12g} historical={HIST_CHI_COMPLETE_T05_FULL:.12g} ok={ok}",
        flush=True,
    )
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
