"""Hydro protocol gates must not pass just because every ratio is finite."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ruban_research_v032.hydro_protocol import (  # noqa: E402
    protocol_c_gate,
    quadrature_gate,
    regularisation_gate,
)


class HydroGateTests(unittest.TestCase):
    def test_minrad_thickness_does_not_pass_protocol_c(self) -> None:
        gate = protocol_c_gate(
            {
                "Thi_full": None,
                "completeness_status": "UNRESOLVED",
                "used_minrad_as_thickness": True,
            },
            ratio=3.9,
        )
        self.assertNotEqual(gate["scientific_status"], "PASS")
        self.assertEqual(gate["execution_state"], "NOT_EXECUTED")

    def test_finite_ratios_are_not_a_regularisation_pass(self) -> None:
        gate = regularisation_gate([3.4, 3.9, 4.1, 4.2])
        self.assertNotEqual(gate["scientific_status"], "PASS")
        self.assertEqual(gate["execution_state"], "EXECUTED")
        self.assertEqual(gate["measured"]["ratios"], [3.4, 3.9, 4.1, 4.2])

    def test_quadrature_requires_both_curves(self) -> None:
        ruban_only = quadrature_gate({"Ruban": [1.0, 1.1]}, required=("Ruban", "T05"))
        self.assertNotEqual(ruban_only["scientific_status"], "PASS")
        self.assertEqual(ruban_only["scientific_status"], "FAIL")
        both = quadrature_gate(
            {"Ruban": [1.0, 1.1, 1.2], "T05": [2.0, 2.1, 2.2]},
            required=("Ruban", "T05"),
        )
        self.assertNotEqual(both["scientific_status"], "PASS")
        self.assertEqual(both["execution_state"], "EXECUTED")


if __name__ == "__main__":
    unittest.main()
