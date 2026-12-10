"""Negative controls for the v0.3.2 report contract builder."""

from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "build_app07_report_contract_v032",
    ROOT / "Outputs_Ruban" / "build_app07_report_contract_v032.py",
)
_MODULE = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(_MODULE)
assemble_contract = _MODULE.assemble_contract


class ReporterNegativeTests(unittest.TestCase):
    def test_source_has_no_hardcoded_chi_fallback(self) -> None:
        text = (
            ROOT / "Outputs_Ruban" / "build_app07_report_contract_v032.py"
        ).read_text(encoding="utf-8")
        self.assertNotIn("0.004990198460098978", text)
        self.assertNotIn("or 0.00499", text)

    def test_missing_chi_stays_null(self) -> None:
        contract = assemble_contract(
            {
                "chi_complete": None,
                "native_residual": None,
                "gates": [],
                "scale_errors": None,
                "candidates": {},
            }
        )
        blob = json.dumps(contract)
        self.assertNotIn("0.00499019846", blob)
        metrics = contract["runs"][0]["metrics"]
        self.assertIsNone(metrics["chi_complete"])
        self.assertIsNone(metrics["native_residual"])
        self.assertIsNone(metrics["abs_diff_native_vs_original"])

    def test_no_cross_candidate_gate_fallback(self) -> None:
        contract = assemble_contract(
            {
                "chi_complete": 0.01,
                "native_residual": 0.02,
                "gates": [
                    {
                        "id": "G_KKT",
                        "candidate_id": "T05_full",
                        "scientific_status": "PASS",
                        "question": "T05 only",
                    }
                ],
                "requested_candidate": "E03_pilot",
                "scale_errors": {"legacy_max_rel": 0.19, "corrected_max_Ev": 1e-14},
                "candidates": {},
            }
        )
        kkt = [g for g in contract["gates"] if g["id"] == "G_KKT"]
        self.assertEqual(kkt[0]["status"], "UNRESOLVED")
        self.assertIn("E03_pilot", kkt[0]["justification"])
        self.assertNotEqual(kkt[0]["status"], "PASS")

    def test_scale_errors_are_copied_not_invented(self) -> None:
        contract = assemble_contract(
            {
                "chi_complete": 0.01,
                "native_residual": 0.02,
                "gates": [],
                "scale_errors": {"legacy_max_rel": 0.19387, "corrected_max_Ev": None},
                "candidates": {},
            }
        )
        hydro = [r for r in contract["runs"] if r["id"] == "hydro_scale"][0]
        self.assertEqual(hydro["metrics"]["legacy_max_rel"], 0.19387)
        self.assertIsNone(hydro["metrics"]["corrected_max_Ev"])

    def test_self_comparison_is_not_agreement(self) -> None:
        contract = assemble_contract(
            {
                "chi_complete": 0.004,
                "native_residual": None,
                "gates": [],
                "scale_errors": {},
                "candidates": {},
            }
        )
        self.assertIsNone(contract["runs"][0]["metrics"]["abs_diff_native_vs_original"])
        self.assertNotEqual(contract["runs"][0]["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
