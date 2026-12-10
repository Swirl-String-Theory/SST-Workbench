"""Scale-covariant velocity, projected fit, C3 sample, and gate hygiene."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ruban_cert_v020.geometry import ruban_trefoil  # noqa: E402
from ruban_research_v031.c3_symmetry import c3_residual  # noqa: E402
from ruban_research_v031.constants import EV_POINTWISE_MAX, GATE_BLOCKED  # noqa: E402
from ruban_research_v031.evidence import make_gate  # noqa: E402
from ruban_research_v031.hydro_velocity import (  # noqa: E402
    filament_velocity,
    legacy_velocity_reference,
    local_induction_coefficient,
    velocity_components,
)
from ruban_research_v031.projected_fit import (  # noqa: E402
    projected_normal_fit,
    validate_projected_fit_cases,
)


def _pointwise(v_ref: np.ndarray, v_scaled: np.ndarray, scale: float) -> float:
    num = float(np.linalg.norm(scale * v_scaled - v_ref))
    den = float(np.linalg.norm(v_ref))
    return num / den


class TestHydroAndGates(unittest.TestCase):
    def test_coefficient_matches_legacy_only_when_r0_is_one(self):
        delta = 0.05
        legacy = local_induction_coefficient(delta, r0=1.0, correction="legacy")
        corrected = local_induction_coefficient(delta, r0=1.0, correction="corrected")
        self.assertAlmostEqual(legacy, corrected, places=12)
        scaled_pair = local_induction_coefficient(0.2, r0=2.0, correction="corrected")
        same_ratio = local_induction_coefficient(0.05, r0=0.5, correction="corrected")
        self.assertAlmostEqual(scaled_pair, same_ratio, places=12)
        legacy_scaled_delta = local_induction_coefficient(0.2, correction="legacy")
        self.assertGreater(abs(legacy_scaled_delta - legacy), 0.1)

    def test_legacy_wrapper_matches_v020(self):
        pts = ruban_trefoil(n=48, r0=0.3)
        a = filament_velocity(pts, delta=0.05, r0=1.0, correction="legacy")
        b = legacy_velocity_reference(pts, delta=0.05)
        self.assertLess(float(np.max(np.abs(a - b))), 1e-12)

    def test_corrected_scale_covariance_and_legacy_failure(self):
        pts = ruban_trefoil(n=48, r0=0.3)
        delta = 0.05
        r0 = 1.0
        v1 = filament_velocity(pts, delta=delta, r0=r0, correction="corrected")
        v_legacy_1 = filament_velocity(pts, delta=delta, r0=r0, correction="legacy")
        scale = 2.0
        v_s = filament_velocity(pts * scale, delta=delta * scale, r0=r0 * scale, correction="corrected")
        v_legacy_s = filament_velocity(
            pts * scale, delta=delta * scale, r0=r0, correction="legacy"
        )
        ev = _pointwise(v1, v_s, scale)
        ev_legacy = _pointwise(v_legacy_1, v_legacy_s, scale)
        self.assertLess(ev, EV_POINTWISE_MAX)
        self.assertGreater(ev_legacy, 1e-3)
        parts = velocity_components(pts, delta=delta, r0=r0, correction="corrected")
        parts_s = velocity_components(
            pts * scale, delta=delta * scale, r0=r0 * scale, correction="corrected"
        )
        self.assertLess(_pointwise(parts["biot_savart"], parts_s["biot_savart"], scale), EV_POINTWISE_MAX)
        self.assertLess(
            _pointwise(parts["local_induction"], parts_s["local_induction"], scale),
            EV_POINTWISE_MAX,
        )

    def test_projected_fit_cases(self):
        report = validate_projected_fit_cases(n=36)
        failed = [c["name"] for c in report["cases"] if not c["ok"]]
        self.assertEqual(failed, [], msg=str(report["cases"]))
        pts = ruban_trefoil(n=36, r0=0.3)
        pure = projected_normal_fit(pts, np.ones_like(pts))
        self.assertIsNotNone(pure["epsilon_perp"])
        self.assertLess(pure["epsilon_perp"], 1e-8)

    def test_analytic_sample_has_spatial_c3(self):
        pts = ruban_trefoil(n=66, r0=0.3)
        rep = c3_residual(pts, n_starts=6)
        self.assertEqual(rep["execution_state"], "EXECUTED")
        self.assertLess(rep["epsilon_C3"], 1e-8)

    def test_c3_blocked_when_n_not_divisible_by_three(self):
        pts = ruban_trefoil(n=64, r0=0.3)
        rep = c3_residual(pts)
        self.assertEqual(rep["execution_state"], "NOT_EXECUTED")
        self.assertIsNone(rep["epsilon_C3"])

    def test_pass_refused_when_not_executed(self):
        gate = make_gate(
            gate_id="G99",
            description="placeholder",
            scientific_status="PASS",
            execution_state="NOT_EXECUTED",
        )
        self.assertEqual(gate["scientific_status"], GATE_BLOCKED)
        self.assertIn("PASS refused", gate["reason"])

    def test_pointwise_helper_zero_at_unit_scale(self):
        v = np.ones((4, 3))
        self.assertEqual(_pointwise(v, v, 1.0), 0.0)
        self.assertTrue(math.isfinite(_pointwise(v, v / 2.0, 2.0)))


if __name__ == "__main__":
    unittest.main()
