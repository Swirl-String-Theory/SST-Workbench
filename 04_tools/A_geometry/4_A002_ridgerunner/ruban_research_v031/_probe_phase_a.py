"""Stage-1 forensic: reproduce T05 complete KKT without moving vertices."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import parse_vect_points  # noqa: E402
from ruban_research_v031.complete_kkt import audit_candidate_complete_kkt  # noqa: E402

OUT = ROOT / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.1"
V030 = ROOT / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.0"

CASES = {
    "T05_full": {
        "vect": V030
        / "experiments"
        / "T05"
        / "full"
        / "rr"
        / "geom_t05.rr"
        / "geom_t05.final.vect",
        "struts": V030
        / "experiments"
        / "T05"
        / "full"
        / "rr"
        / "geom_t05.rr"
        / "geom_t05.final.struts",
        "native_residual": 0.0049902,
        "external_complete": 0.00499019846014805,
        "external_strut_only": 0.01097675389875266,
    },
    "T05_pilot": {
        "vect": V030
        / "experiments"
        / "T05"
        / "pilot"
        / "rr"
        / "geom_t05.rr"
        / "geom_t05.final.vect",
        "struts": V030
        / "experiments"
        / "T05"
        / "pilot"
        / "rr"
        / "geom_t05.rr"
        / "geom_t05.final.struts",
        "native_residual": 0.00499513,
        "external_complete": 0.004995125,
        "external_strut_only": 0.01096791049671457,
    },
}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "audit").mkdir(parents=True, exist_ok=True)
    summary = {}
    for cid, cfg in CASES.items():
        pts = parse_vect_points(cfg["vect"])
        rep = audit_candidate_complete_kkt(
            pts,
            cfg["struts"],
            native_residual=cfg["native_residual"],
            candidate_id=cid,
        )
        prim = rep["primary"]
        summary[cid] = {
            "N": len(pts),
            "shape": prim["shape"],
            "n_kinks_modelled": prim["n_kinks_modelled"],
            "chi_strut_only": prim["chi_strut_only"],
            "chi_complete": prim["chi_complete"],
            "native": cfg["native_residual"],
            "abs_diff_native": prim["abs_diff_vs_native"],
            "abs_diff_external_complete": abs(
                float(prim["chi_complete"]) - float(cfg["external_complete"])
            ),
            "abs_diff_external_strut_only": abs(
                float(prim["chi_strut_only"]) - float(cfg["external_strut_only"])
            ),
            "minrad_grad_ok": rep["minrad_gradient_all_ok"],
            "kink_locations": rep["kink_locations"],
            "chi_normalized_kink_cols": rep["kkt_native_contacts_normalized_kink_cols"][
                "chi_complete"
            ],
            "chi_indep_contacts": rep["kkt_independent_contacts"]["chi_complete"],
            "n_indep_kinks": rep["kkt_independent_contacts"]["n_kinks_modelled"],
        }
        out_path = OUT / "audit" / f"complete_kkt_{cid}.json"
        out_path.write_text(json.dumps(rep, indent=2, default=str), encoding="utf-8")
        print(cid, json.dumps(summary[cid], indent=2, default=str))

    (OUT / "audit" / "phase_a_probe_summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )
    # PASS check vs frozen tolerance 1e-5
    for cid, s in summary.items():
        ok = s["abs_diff_native"] is not None and s["abs_diff_native"] <= 1e-5
        print(
            f"GATE G07 {cid}: {'PASS' if ok else 'FAIL'} "
            f"abs_diff={s['abs_diff_native']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
