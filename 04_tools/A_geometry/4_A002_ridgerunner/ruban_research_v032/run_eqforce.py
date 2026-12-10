#!/usr/bin/env python3
"""Measure original-objective chi on the v0.3.1 E03 pilot. Do not modify that output."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import parse_vect_points  # noqa: E402
from ruban_research_v030.struts import parse_struts_file_fractional  # noqa: E402
from ruban_research_v031.complete_kkt import evaluate_complete_kkt  # noqa: E402
from ruban_research_v031.evidence import jdump, jload  # noqa: E402
from ruban_research_v032.constants import CHI_KKT_MAX, OBJECTIVE_ORIGINAL  # noqa: E402
from ruban_research_v032.contact_status import classify_contact_file  # noqa: E402
from ruban_research_v032.eqforce_audit import certification_uses_original, read_sites  # noqa: E402
from ruban_research_v032.paths import E03_PILOT_RESULT, OUT  # noqa: E402


def main() -> int:
    doc = jload(E03_PILOT_RESULT)
    vect = Path(doc["rr"]["final_vect"])
    struts = Path(doc["rr"]["final_struts"])
    pts = parse_vect_points(vect)
    filed = classify_contact_file(struts)
    data = filed.get("data") or {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0}
    native = doc["rr"].get("residual_native")
    rep = evaluate_complete_kkt(pts, data, native_residual=native)
    rule = certification_uses_original(True, rep["chi_complete"], native)
    payload = {
        "candidate": "E03_pilot",
        "eq_force_on": True,
        "chi_original": rep["chi_complete"],
        "native_residual": native,
        "abs_diff": None if native is None else abs(rep["chi_complete"] - float(native)),
        "original_counts_for_certification": True,
        "native_counts_for_certification": False,
        "chi_original_le_0_005": bool(rep["chi_complete"] <= CHI_KKT_MAX),
        "objective": OBJECTIVE_ORIGINAL,
        "contact_status": filed["contact_status"],
        "n_struts": filed["n_struts"],
        "n_kinks_modelled": rep["n_kinks_modelled"],
        "sites_found": sum(1 for row in read_sites() if row["found"]),
        "certification_rule": rule,
    }
    jdump(OUT / "audit" / "eqforce_e03.json", payload)
    print(
        f"E03 chi_original={rep['chi_complete']:.6g} native={native} "
        f"certifies={payload['chi_original_le_0_005']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
