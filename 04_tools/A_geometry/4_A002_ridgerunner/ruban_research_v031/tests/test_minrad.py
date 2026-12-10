"""MinRad branch values, gradients, and nondifferentiable min."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ruban_research_v031.minrad import (  # noqa: E402
    active_kink_columns,
    detect_active_minrad,
    minrad_branches_at,
    minrad_gradient_analytical,
    minrad_value,
    select_active_branch,
    turning_angle,
    verify_minrad_gradient,
)


def _rectangle() -> np.ndarray:
    return np.array(
        [
            [0.0, 0.0, 0.0],
            [2.0, 0.0, 0.0],
            [2.0, 1.0, 0.0],
            [0.0, 1.0, 0.0],
        ],
        dtype=np.float64,
    )


def _square() -> np.ndarray:
    return np.array(
        [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [1.0, 1.0, 0.0],
            [0.0, 1.0, 0.0],
        ],
        dtype=np.float64,
    )


class TestMinRad(unittest.TestCase):
    def test_turning_angle_right_angle(self):
        theta = turning_angle(np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))
        self.assertAlmostEqual(theta, 0.5 * math.pi, places=12)

    def test_incoming_and_outgoing_branches(self):
        pts = _rectangle()
        # Vertex 1: incoming length 2, outgoing length 1, turn pi/2.
        info = minrad_branches_at(pts, 1)
        self.assertAlmostEqual(info["R_minus"], 1.0, places=12)
        self.assertAlmostEqual(info["R_plus"], 0.5, places=12)
        self.assertEqual(select_active_branch(info), "plus")
        # Vertex 0 uses the periodic predecessor and is the incoming-active corner.
        info0 = minrad_branches_at(pts, 0)
        self.assertAlmostEqual(info0["R_minus"], 0.5, places=12)
        self.assertAlmostEqual(info0["R_plus"], 1.0, places=12)
        self.assertEqual(select_active_branch(info0), "minus")

    def test_equal_edges_both_branches(self):
        pts = _square()
        info = minrad_branches_at(pts, 0)
        self.assertAlmostEqual(info["R_minus"], 0.5, places=12)
        self.assertAlmostEqual(info["R_plus"], 0.5, places=12)
        self.assertIsNone(select_active_branch(info))
        cols, _lams, meta = active_kink_columns(
            pts,
            [{"vertex": 0, "mr": 0.5, "multiplier_native": 0.0}],
        )
        self.assertEqual(cols.shape[1], 2)
        self.assertEqual({m["branch"] for m in meta}, {"minus", "plus"})

    def test_min_is_nondifferentiable_at_equal_edges(self):
        pts = _square()
        g_m = minrad_gradient_analytical(pts, 1, "minus")
        g_p = minrad_gradient_analytical(pts, 1, "plus")
        self.assertGreater(float(np.linalg.norm(g_m - g_p)), 1e-8)
        # One-sided changes of min(R-, R+) disagree with either single branch
        # being the derivative of the min at the switch.
        eps = 1e-6
        base = min(minrad_value(pts, 1, "minus"), minrad_value(pts, 1, "plus"))
        plus = pts.copy()
        plus[2, 1] += eps
        minus = pts.copy()
        minus[2, 1] -= eps
        forward = (
            min(minrad_value(plus, 1, "minus"), minrad_value(plus, 1, "plus")) - base
        ) / eps
        backward = (
            base - min(minrad_value(minus, 1, "minus"), minrad_value(minus, 1, "plus"))
        ) / eps
        self.assertGreater(abs(forward - backward), 1e-4)

    def test_near_straight_and_near_reversal(self):
        straight = np.array(
            [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 1e-16, 0.0], [1.0, 1.0, 0.0]],
            dtype=np.float64,
        )
        info = minrad_branches_at(straight, 1)
        self.assertTrue(info["near_colinear"])
        self.assertEqual(minrad_gradient_analytical(straight, 1, "plus").sum(), 0.0)

        direction = np.array([math.cos(0.9 * math.pi), math.sin(0.9 * math.pi), 0.0])
        sharp = np.array(
            [
                [0.0, 0.0, 0.0],
                [1.0, 0.0, 0.0],
                [1.0, 0.0, 0.0] + direction,
                [0.2, 1.0, 0.0],
            ],
            dtype=np.float64,
        )
        wide = minrad_branches_at(sharp, 1)
        self.assertFalse(wide["near_colinear"])
        self.assertGreater(wide["theta"], 0.8 * math.pi)
        self.assertTrue(math.isfinite(wide["R_minus"]))
        self.assertLess(wide["MinRad"], 1.0)

    def test_zero_length_edge(self):
        pts = np.array(
            [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
            dtype=np.float64,
        )
        info = minrad_branches_at(pts, 1)
        self.assertTrue(info["degenerate"])
        detected = detect_active_minrad(pts, a_target=0.5)
        self.assertNotIn(1, [row["vertex"] for row in detected])

    def test_periodic_index(self):
        pts = _rectangle()
        a = minrad_branches_at(pts, 0)
        b = minrad_branches_at(pts, 4)
        self.assertEqual(a["vertex"], 0)
        self.assertEqual(b["vertex"], 0)
        self.assertAlmostEqual(a["R_minus"], b["R_minus"], places=12)
        self.assertAlmostEqual(a["R_plus"], b["R_plus"], places=12)

    def test_analytical_gradient_matches_finite_difference(self):
        pts = _rectangle()
        report = verify_minrad_gradient(pts, 1, "plus")
        self.assertTrue(report["ok"], msg=str(report))
        report_m = verify_minrad_gradient(pts, 0, "minus")
        self.assertTrue(report_m["ok"], msg=str(report_m))


if __name__ == "__main__":
    unittest.main()
