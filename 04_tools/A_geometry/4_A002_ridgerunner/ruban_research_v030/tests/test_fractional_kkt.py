"""Unit tests for fractional strut parse + KKT gradients."""

from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ruban_research_v030.fractional_kkt import (  # noqa: E402
    fractional_strut_gradient_full,
    fractional_strut_gradient_native_half,
    verify_gradient_finite_difference,
)
from ruban_research_v030.struts import (  # noqa: E402
    parse_struts_file_fractional,
    reconstruct_strut_distances,
    strut_endpoints,
)


class TestFractionalStruts(unittest.TestCase):
    def test_parse_octrope_order(self):
        text = (
            "STRUTS \n"
            "1 0 \n"
            "0 0 10 20  0.25 0.75  1.0  0.5\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "t.struts"
            p.write_text(text, encoding="utf-8")
            data = parse_struts_file_fractional(p)
        self.assertEqual(data["n_struts"], 1)
        s = data["struts"][0]
        self.assertEqual(s["lead_vert_a"], 10)
        self.assertEqual(s["lead_vert_b"], 20)
        self.assertAlmostEqual(s["s"], 0.25)
        self.assertAlmostEqual(s["t"], 0.75)
        self.assertAlmostEqual(s["multiplier_native"], 0.5)

    def test_endpoint_reconstruction(self):
        n = 64
        t = 2 * math.pi * np.arange(n) / n
        pts = np.column_stack([np.cos(t), np.sin(t), 0.1 * np.sin(3 * t)])
        strut = {"lead_vert_a": 3, "s": 0.3, "lead_vert_b": 40, "t": 0.7, "length": None}
        p, q = strut_endpoints(pts, strut)
        expected_p = 0.7 * pts[3] + 0.3 * pts[4]
        expected_q = 0.3 * pts[40] + 0.7 * pts[41]
        self.assertTrue(np.allclose(p, expected_p))
        self.assertTrue(np.allclose(q, expected_q))

    def test_factor_two_gradients(self):
        n = 48
        t = 2 * math.pi * np.arange(n) / n
        pts = np.column_stack([np.cos(t), np.sin(t), 0.2 * np.cos(2 * t)])
        full = fractional_strut_gradient_full(pts, 5, 0.2, 20, 0.8)
        half = fractional_strut_gradient_native_half(pts, 5, 0.2, 20, 0.8)
        self.assertTrue(np.allclose(half, 0.5 * full))

    def test_fd_gradient(self):
        n = 48
        t = 2 * math.pi * np.arange(n) / n
        pts = np.column_stack([np.cos(t), np.sin(t), 0.15 * np.sin(2 * t)])
        strut = {"lead_vert_a": 7, "s": 0.4, "lead_vert_b": 25, "t": 0.55}
        rep = verify_gradient_finite_difference(pts, strut, scale="full")
        self.assertTrue(rep["ok"], msg=rep)

    def test_distance_matches_reported_length(self):
        n = 32
        t = 2 * math.pi * np.arange(n) / n
        pts = np.column_stack([np.cos(t), np.sin(t), np.zeros(n)])
        strut = {
            "lead_vert_a": 2,
            "s": 0.5,
            "lead_vert_b": 18,
            "t": 0.5,
        }
        p, q = strut_endpoints(pts, strut)
        dist = float(np.linalg.norm(p - q))
        data = {"struts": [{**strut, "length": dist}]}
        audit = reconstruct_strut_distances(pts, data)
        self.assertLess(audit["max_abs_distance_error"], 1e-12)


if __name__ == "__main__":
    unittest.main()
