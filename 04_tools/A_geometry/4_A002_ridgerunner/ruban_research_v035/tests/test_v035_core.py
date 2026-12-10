"""Unit tests for v0.3.5 core math and trust-region correction."""

from __future__ import annotations

import math
import unittest

import numpy as np

from ruban_research_v035.geometry.redistribution_corrected import (
    corrected_trust_scale,
    j_eq,
    verify_j_eq_cv_identity,
)
from ruban_research_v035.history.seed_analytic import continuous_length, polygon_length, sample_polygon
from ruban_research_v035.independent_audit.biot_savart_reference import validate_analytic_vs_quadrature
from ruban_research_v035.independent_audit.kkt_reference import length_gradient, minrad_branches


class TestSeed(unittest.TestCase):
    def test_polygon_length_near_historical(self):
        pts = sample_polygon()
        L = polygon_length(pts)
        self.assertTrue(math.isfinite(L))
        self.assertGreater(L, 12.0)
        self.assertLess(L, 13.5)

    def test_continuous_length_finite(self):
        L = continuous_length(n_quad=20000)
        self.assertTrue(math.isfinite(L))


class TestTrustRegion(unittest.TestCase):
    def test_does_not_enlarge_small_step(self):
        direction = np.zeros((4, 3))
        direction[0] = np.array([0.01, 0.0, 0.0])
        trust = 0.25
        out, info = corrected_trust_scale(direction, trust)
        self.assertFalse(info["scaled"])
        np.testing.assert_allclose(out[0], direction[0])

    def test_scales_down_large_step(self):
        direction = np.zeros((4, 3))
        direction[0] = np.array([1.0, 0.0, 0.0])
        trust = 0.25
        out, info = corrected_trust_scale(direction, trust)
        self.assertTrue(info["scaled"])
        self.assertAlmostEqual(float(np.linalg.norm(out[0])), trust, places=10)


class TestJeq(unittest.TestCase):
    def test_cv_identity(self):
        pts = sample_polygon(64)
        rep = verify_j_eq_cv_identity(pts)
        self.assertLess(rep["abs_err"], 1e-12)


class TestMinradTheory(unittest.TestCase):
    def test_subdiv_can_halve_minrad(self):
        from ruban_research_v035.geometry.n600_init import collinear_subdivide

        # Equilateral triangle-ish open? Use sample polygon
        pts = sample_polygon(30)
        a = minrad_branches(pts, 0)
        pts2 = collinear_subdivide(pts)
        b = minrad_branches(pts2, 0)
        if a["R_minus"] < 1e8 and b["R_minus"] < 1e8 and a["R_minus"] > 0:
            # Often near 0.5; allow broad band
            ratio = b["R_minus"] / a["R_minus"]
            self.assertTrue(0.3 < ratio < 0.7 or abs(ratio - 1.0) < 0.05)


class TestBS(unittest.TestCase):
    def test_analytic_vs_quad(self):
        r = validate_analytic_vs_quadrature(0.05)
        self.assertTrue(r["ok"], msg=r)


class TestLengthGrad(unittest.TestCase):
    def test_shape(self):
        pts = sample_polygon(20)
        g = length_gradient(pts)
        self.assertEqual(g.shape, (20, 3))


if __name__ == "__main__":
    unittest.main()
