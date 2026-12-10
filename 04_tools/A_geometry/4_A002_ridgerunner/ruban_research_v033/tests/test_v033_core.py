"""Core v0.3.3 checks. These do not import v031.minrad."""

from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from ruban_research_v033.active_set import sensitivity_ladder
from ruban_research_v033.constants import TOL_CONTACT_ACTIVATION_REL
from ruban_research_v033.contact_completeness import compare_contact_sets
from ruban_research_v033.hydro_kernel import segment_quadrature_report
from ruban_research_v033.minrad import minrad_branches_at
from ruban_research_v033.redistribution import nonlinear_accept


def _polygon(n: int = 12, radius: float = 1.0) -> np.ndarray:
    theta = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([radius * np.cos(theta), radius * np.sin(theta), np.zeros(n)], axis=1)


class MinradCuspTests(unittest.TestCase):
    def test_straight_is_infinite_and_cusp_is_zero(self) -> None:
        straight = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0], [3.0, 1.0, 0.0]])
        info = minrad_branches_at(straight, 1)
        self.assertTrue(info["near_straight"])
        self.assertTrue(np.isinf(info["MinRad"]))
        cusp = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
        folded = minrad_branches_at(cusp, 1)
        self.assertTrue(folded["near_cusp"])
        self.assertEqual(folded["MinRad"], 0.0)

    def test_package_does_not_import_v031_minrad(self) -> None:
        root = Path(__file__).resolve().parents[1]
        for path in root.glob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("ruban_research_v031.minrad", text)
            self.assertNotIn("v031 import minrad", text)


class HydroSegmentTests(unittest.TestCase):
    def test_analytic_segment_matches_gauss_legendre(self) -> None:
        report = segment_quadrature_report()
        self.assertTrue(report["executed"])
        self.assertTrue(report["pass"], msg=report["max_rel_err_at_highest_Ng"])


class ContactAndActiveSetTests(unittest.TestCase):
    def test_min_distance_agreement_is_not_completeness(self) -> None:
        pts = _polygon(16, 1.0)
        native = {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0}
        report = compare_contact_sets(pts, native, a_target=0.05)
        self.assertIn("sets_complete", report)
        self.assertTrue(report["agreement_is_not_completeness"])
        self.assertIsNone(report["min_distance_agrees"])

    def test_primary_tolerance_is_not_the_chi_minimum(self) -> None:
        pts = _polygon(10, 0.4)
        ladder = sensitivity_ladder(pts, a_target=0.2)
        self.assertFalse(ladder["min_chi_tol_was_used"])
        self.assertEqual(ladder["primary_tol"], TOL_CONTACT_ACTIVATION_REL)
        self.assertTrue(ladder["primary"]["preregistered_primary"])


class EqMultiplierSourceTests(unittest.TestCase):
    def test_production_main_discards_explicit_multiplier(self) -> None:
        from ruban_research_v033.run_eqmult import _source_defect

        defect = _source_defect()
        self.assertTrue(defect["source_defect_wipe"])


class RedistributionTests(unittest.TestCase):
    def test_length_cap_rejects_a_large_stretch(self) -> None:
        pts = _polygon(8, 1.0)
        stretched = pts * 1.01
        ok, reasons, _info = nonlinear_accept(pts, stretched, mean_edge=float(np.mean(np.linalg.norm(np.roll(pts, -1, 0) - pts, axis=1))))
        self.assertFalse(ok)
        self.assertTrue(any("length" in reason for reason in reasons))


if __name__ == "__main__":
    unittest.main()
