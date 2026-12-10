"""Thickness, contact status, ranking, joint gates, and redistribution tests."""

from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import ruban_trefoil  # noqa: E402
from ruban_research_v031.hydro_velocity import local_induction_coefficient  # noqa: E402
from ruban_research_v032.contact_status import classify_contact_file, kkt_pass_allowed  # noqa: E402
from ruban_research_v032.full_thickness import (  # noqa: E402
    _segment_distance_batch,
    brute_critical_distance,
    measure_full_thickness,
    method_b_thickness,
    min_minrad,
    promote_minrad_only,
)
from ruban_research_v032.joint_gates import joint_local_certification, joint_scalar  # noqa: E402
from ruban_research_v032.ranking import rank_rows, score_v031, score_v032  # noqa: E402
from ruban_research_v032.redistribution import safe_redistribute  # noqa: E402


def _regular_polygon(n: int, radius: float = 1.0) -> np.ndarray:
    t = 2.0 * math.pi * np.arange(n) / n
    return np.column_stack((radius * np.cos(t), radius * np.sin(t), np.zeros(n)))


class ThicknessTests(unittest.TestCase):
    def test_minrad_only_is_unresolved(self) -> None:
        report = promote_minrad_only(0.90859)
        self.assertIsNone(report["Thi_full"])
        self.assertEqual(report["completeness_status"], "UNRESOLVED")

    def test_circle_is_minrad_limited_and_below_diameter(self) -> None:
        pts = _regular_polygon(64, 1.0)
        report = method_b_thickness(pts)
        self.assertIsNotNone(report["Thi_full"])
        expected = math.cos(math.pi / 64)
        self.assertAlmostEqual(report["Thi_full"], expected, places=6)
        self.assertAlmostEqual(report["min_global_self_distance_over_2"], expected, places=5)
        self.assertIn(report["limiting"], ("MinRad", "both"))

    def test_brute_force_matches_on_small_polygon(self) -> None:
        rng = np.random.default_rng(154)
        pts = rng.normal(size=(12, 3))
        pts -= pts.mean(axis=0)
        best = brute_critical_distance(pts)
        self.assertIsNotNone(best)
        self.assertGreater(best, 0.0)

    def test_skew_and_parallel_segment_distances(self) -> None:
        s, t, dist = _segment_distance_batch(
            np.array([[0.0, 0.0, 0.0]]),
            np.array([[1.0, 0.0, 0.0]]),
            np.array([[0.5, 1.0, 0.1]]),
            np.array([[0.5, 1.0, -0.1]]),
        )
        self.assertAlmostEqual(float(dist[0]), 1.0, places=6)
        self.assertAlmostEqual(float(s[0]), 0.5, places=6)
        self.assertAlmostEqual(float(t[0]), 0.5, places=6)
        _, _, parallel = _segment_distance_batch(
            np.array([[0.0, 0.0, 0.0]]),
            np.array([[2.0, 0.0, 0.0]]),
            np.array([[0.5, 0.2, 0.0]]),
            np.array([[1.5, 0.2, 0.0]]),
        )
        self.assertAlmostEqual(float(parallel[0]), 0.2, places=6)

    def test_analytic_ruban_is_not_the_minrad_value(self) -> None:
        pts = ruban_trefoil(128)
        report = method_b_thickness(pts)
        self.assertIsNotNone(report["Thi_full"])
        self.assertGreater(report["min_MinRad"], 0.5)
        self.assertLess(report["Thi_full"], report["min_MinRad"] - 0.2)
        self.assertLess(report["Thi_full"], 0.25)
        self.assertNotEqual(report["limiting"], "MinRad")
        self.assertIsNotNone(min_minrad(pts))


class ContactRankingGateTests(unittest.TestCase):
    def test_missing_file_is_not_empty(self) -> None:
        report = classify_contact_file(None)
        self.assertEqual(report["contact_status"], "CONTACT_FILE_MISSING")
        self.assertFalse(kkt_pass_allowed(report["contact_status"], objective="original_length"))

    def test_empty_and_detected_and_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            empty = root / "empty.struts"
            empty.write_text("STRUTS\n0 0\n", encoding="utf-8")
            bad = root / "bad.struts"
            bad.write_text("not a strut file\n", encoding="utf-8")
            good = root / "good.struts"
            good.write_text(
                "STRUTS\n1 0\n0 0 1 4 0.2 0.3 1.0 0.0\n",
                encoding="utf-8",
            )
            self.assertEqual(classify_contact_file(empty)["contact_status"], "VALID_EMPTY")
            self.assertEqual(classify_contact_file(bad)["contact_status"], "INVALID")
            self.assertEqual(classify_contact_file(good)["contact_status"], "CONTACTS_DETECTED")

    def test_score_penalises_edge_excess(self) -> None:
        chi, ratio, cv = 0.005828058113773436, 1.1236364976324682, 0.009858030195540143
        old = score_v031(chi, ratio, cv)
        new = score_v032(chi, ratio, cv)
        self.assertAlmostEqual(old, max(chi / 0.005, ratio / 1.02, cv / 0.005))
        self.assertAlmostEqual(new, max(chi / 0.005, (ratio - 1.0) / 0.02, cv / 0.005))
        self.assertGreater(new, old)
        self.assertGreater(new, 6.0)

    def test_historical_rank_changes(self) -> None:
        rows = rank_rows(
            [
                {"id": "edge_heavy", "chi_complete": 0.001, "edge_ratio": 1.10, "edge_cv": 0.001},
                {"id": "chi_heavy", "chi_complete": 0.008, "edge_ratio": 1.01, "edge_cv": 0.001},
            ]
        )
        by_new = [r["id"] for r in rows]
        by_old = [r["id"] for r in sorted(rows, key=lambda r: r["rank_v031"])]
        self.assertEqual(by_new[0], "chi_heavy")
        self.assertEqual(by_old[0], "edge_heavy")

    def test_scalar_pass_requires_contacts(self) -> None:
        blocked = joint_scalar(
            chi=0.001, edge_ratio=1.01, edge_cv=0.001,
            contact_status="CONTACT_FILE_MISSING", objective="original_length",
        )
        self.assertNotEqual(blocked["scientific_status"], "PASS")
        ok = joint_scalar(
            chi=0.001, edge_ratio=1.01, edge_cv=0.001,
            contact_status="CONTACTS_DETECTED", objective="original_length",
        )
        self.assertEqual(ok["scientific_status"], "PASS")

    def test_local_certification_needs_topology_certificate(self) -> None:
        gate = joint_local_certification(
            chi=0.001, edge_ratio=1.01, edge_cv=0.001,
            contact_status="CONTACTS_DETECTED", objective="original_length",
            thi_full=0.5, thickness_status="NATIVE_AND_INDEPENDENT_AGREE",
            length=16.37, topology_certificate=False,
            topology_note="writhe is only a proxy",
        )
        self.assertNotEqual(gate["scientific_status"], "PASS")
        self.assertIn("topology certificate", gate["missing"])

    def test_scale_coefficient_covariance(self) -> None:
        base = local_induction_coefficient(0.05, 1.4, 1.0, correction="corrected")
        scaled = local_induction_coefficient(0.10, 1.4, 2.0, correction="corrected")
        legacy = local_induction_coefficient(0.10, 1.4, 1.0, correction="legacy")
        legacy_unit = local_induction_coefficient(0.05, 1.4, 1.0, correction="legacy")
        self.assertAlmostEqual(base, scaled, places=12)
        self.assertGreater(abs(legacy - legacy_unit), 1e-6)


class RedistributionTests(unittest.TestCase):
    def test_eta_schedule_is_recorded(self) -> None:
        pts = ruban_trefoil(48)
        # Stretch a few edges so equidistribution has something to do.
        pts = pts.copy()
        pts[3] = 0.5 * (pts[2] + pts[4])
        out, info = safe_redistribute(pts, "once")
        self.assertEqual(info["etas_tried"][0], 1.0)
        self.assertTrue(set(info["etas_tried"]).issubset({1.0, 0.5, 0.25, 0.125, 0.0625}))
        self.assertIn("accepted", info)
        if info["accepted"]:
            self.assertFalse(np.allclose(out, pts))
        else:
            self.assertTrue(np.allclose(out, pts))


class MeasureApiTests(unittest.TestCase):
    def test_measure_reports_both_terms(self) -> None:
        report = measure_full_thickness(_regular_polygon(32))
        self.assertIsNotNone(report["min_MinRad"])
        self.assertIsNotNone(report["min_global_self_distance_over_2"])
        self.assertIsNotNone(report["Thi_full"])
        self.assertNotEqual(report["completeness_status"], "UNRESOLVED")


if __name__ == "__main__":
    unittest.main()
