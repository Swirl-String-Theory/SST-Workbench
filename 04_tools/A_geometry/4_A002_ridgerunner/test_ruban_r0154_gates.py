#!/usr/bin/env python3
"""Unit tests for ruban_r0154_gates.py."""

from __future__ import annotations

import math
import unittest

from ruban_r0154_gates import (
    CHI_KKT_MAX,
    GILBERT_ROP_RAD_3_1,
    STATUS_NEAR_IDEAL_CAND,
    STATUS_RELAXED,
    STATUS_SEED,
    STATUS_STRICT,
    assign_status,
    edge_length_stats,
    evaluate_gates,
    relative_excess,
    relative_spread,
    ropelength,
)


class TestRopelength(unittest.TestCase):
    def test_radius_convention_unit_diameter(self) -> None:
        # Ideal trefoil at a=0.5 (D=1): L≈16.3715 → Rop_rad≈32.743
        self.assertAlmostEqual(ropelength(16.3715, 0.5), 32.743, places=10)

    def test_scale_invariance(self) -> None:
        # Same shape at a=0.08 should give same Rop_rad.
        L = 32.743 * 0.08
        self.assertAlmostEqual(ropelength(L, 0.08), 32.743, places=10)

    def test_rejects_nonpositive_radius(self) -> None:
        with self.assertRaises(ValueError):
            ropelength(1.0, 0.0)


class TestRelativeMetrics(unittest.TestCase):
    def test_relative_excess(self) -> None:
        self.assertAlmostEqual(relative_excess(33.0, 32.743), (33.0 - 32.743) / 32.743)

    def test_relative_spread(self) -> None:
        self.assertAlmostEqual(relative_spread([10.0, 10.001, 10.002]), 0.0002)
        self.assertIsNone(relative_spread([1.0]))


class TestEdgeStats(unittest.TestCase):
    def test_unit_square_like_triangle_equilateral(self) -> None:
        # Equilateral triangle side 1.
        h = math.sqrt(3) / 2
        pts = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.5, h, 0.0)]
        st = edge_length_stats(pts)
        self.assertAlmostEqual(st["ell_ratio"], 1.0, places=12)
        self.assertAlmostEqual(st["ell_cv"], 0.0, places=12)
        self.assertAlmostEqual(st["length"], 3.0, places=12)


class TestEvaluateGates(unittest.TestCase):
    def test_all_pass(self) -> None:
        result = evaluate_gates(
            chi_kkt=1e-3,
            rop=GILBERT_ROP_RAD_3_1 * (1 + 1e-4),
            multistart_rops=[32.74, 32.741, 32.742],
            rop_600=32.74,
            rop_1200=32.741,
            ell_ratio=1.01,
            ell_cv=1e-3,
        )
        self.assertTrue(result["all_strict_gates_pass"])
        for name, row in result["checks"].items():
            self.assertTrue(row["pass"], msg=name)

    def test_chi_fail(self) -> None:
        result = evaluate_gates(
            chi_kkt=CHI_KKT_MAX * 2,
            rop=GILBERT_ROP_RAD_3_1,
            multistart_rops=[32.74, 32.7401],
            rop_600=32.74,
            rop_1200=32.7401,
            ell_ratio=1.0,
            ell_cv=0.0,
        )
        self.assertFalse(result["all_strict_gates_pass"])
        self.assertFalse(result["checks"]["chi_KKT"]["pass"])

    def test_missing_multistart_fails_closed(self) -> None:
        result = evaluate_gates(
            chi_kkt=1e-4,
            rop=GILBERT_ROP_RAD_3_1,
            multistart_rops=None,
            rop_600=32.74,
            rop_1200=32.74,
            ell_ratio=1.0,
            ell_cv=0.0,
        )
        self.assertFalse(result["checks"]["eps_multistart"]["pass"])
        self.assertFalse(result["checks"]["eps_multistart"]["tested"])


class TestAssignStatus(unittest.TestCase):
    def test_seed_only(self) -> None:
        label, _ = assign_status(is_seed_only=True)
        self.assertEqual(label, STATUS_SEED)

    def test_never_auto_certified(self) -> None:
        gates = evaluate_gates(
            chi_kkt=1e-4,
            rop=GILBERT_ROP_RAD_3_1,
            multistart_rops=[32.743, 32.7431],
            rop_600=32.743,
            rop_1200=32.743,
            ell_ratio=1.0,
            ell_cv=0.0,
        )
        label, text = assign_status(
            residual_converged=True,
            chi_kkt=1e-4,
            gate_result=gates,
            has_contact_set=True,
        )
        self.assertEqual(label, STATUS_STRICT)
        self.assertIn("certified smooth upper bound", text.lower())

    def test_near_ideal_candidate(self) -> None:
        gates = evaluate_gates(
            chi_kkt=1e-3,
            rop=GILBERT_ROP_RAD_3_1 * 1.01,  # fails eps_Rop
            multistart_rops=[32.7, 33.0],
            rop_600=33.0,
            rop_1200=34.0,
            ell_ratio=1.05,
            ell_cv=0.01,
        )
        label, _ = assign_status(
            residual_converged=True,
            chi_kkt=1e-3,
            gate_result=gates,
            has_contact_set=True,
        )
        self.assertEqual(label, STATUS_NEAR_IDEAL_CAND)

    def test_relaxed(self) -> None:
        gates = evaluate_gates(
            chi_kkt=0.05,
            rop=40.0,
            multistart_rops=None,
            ell_ratio=1.2,
            ell_cv=0.1,
        )
        label, _ = assign_status(
            residual_converged=False,
            chi_kkt=0.05,
            gate_result=gates,
            has_contact_set=False,
        )
        self.assertEqual(label, STATUS_RELAXED)


if __name__ == "__main__":
    unittest.main()
