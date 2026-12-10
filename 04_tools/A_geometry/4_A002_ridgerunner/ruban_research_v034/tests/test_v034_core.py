"""Unit tests for v0.3.4 protocol-completion helpers."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

from ruban_research_v034.constants import TOL_PRIMAL_FEAS_REL, VERSION
from ruban_research_v034.contracts import (
    ContractViolation,
    assert_launch_matches_contract,
    make_contract,
)
from ruban_research_v034.eq_force import equilateralization_force, force_linearity_report
from ruban_research_v034.fixed_edge_eval import fixed_edge_sample_points
from ruban_research_v034.redistribution import nonlinear_accept


def _circle(n: int = 48, radius: float = 2.0) -> np.ndarray:
    theta = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([radius * np.cos(theta), radius * np.sin(theta), np.zeros(n)], axis=1)


class TestContracts(unittest.TestCase):
    def test_argv_mismatch_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "fake.exe"
            exe.write_bytes(b"abc")
            contract = make_contract(
                experiment_id="T",
                parent_vect=None,
                parent_sha256=None,
                contact_sha256=None,
                executable=exe,
                argv=["--EqOn", "-s", "100", "--StopTime=2", "--EqForceOn"],
                budgets={},
                stop_rules={},
            )
            with self.assertRaises(ContractViolation):
                assert_launch_matches_contract(
                    contract,
                    executable=exe,
                    argv=["--EqOn", "-s", "100", "--StopTime=2"],
                )


class TestEqForce(unittest.TestCase):
    def test_linearity(self) -> None:
        pts = _circle()
        report = force_linearity_report(pts)
        self.assertTrue(report["pass"])
        f1 = equilateralization_force(pts, 1.0)
        f05 = equilateralization_force(pts, 0.5)
        self.assertLess(np.linalg.norm(f05 - 0.5 * f1), 1e-12)


class TestFixedEdge(unittest.TestCase):
    def test_ne_equals_m_times_ng(self) -> None:
        pts = _circle(30)
        samples, weights = fixed_edge_sample_points(pts, 4)
        self.assertEqual(len(samples), 4 * len(pts))
        self.assertAlmostEqual(float(np.sum(weights)), float(np.sum(np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1))), places=10)


class TestRedistributionAccept(unittest.TestCase):
    def test_rejects_thickness_below_target(self) -> None:
        before = _circle(radius=3.0)
        after = _circle(radius=0.2)  # Thi << a_target
        ok, reasons, info = nonlinear_accept(before, after, mean_edge=1.0)
        self.assertFalse(ok)
        self.assertTrue(any("a_target" in r or "TOL_PRIMAL_FEAS_REL" in r for r in reasons))
        self.assertEqual(info["tol_primal_feas_rel"], TOL_PRIMAL_FEAS_REL)


class TestVersion(unittest.TestCase):
    def test_version(self) -> None:
        self.assertEqual(VERSION, "0.3.4")


class TestGpuParityHelper(unittest.TestCase):
    def test_framework_dd32_paths_pinned(self) -> None:
        from ruban_research_v034.gpu_parity import (
            DD32_INSTANCE,
            DD32_MIN_IMPROVEMENT,
            DD32_TOL,
            FRAMEWORK_ROOT,
        )

        self.assertTrue(FRAMEWORK_ROOT.name.startswith("SST_Falsifier_Framework_v1.1.2"))
        self.assertTrue((DD32_INSTANCE / "native" / "cpp" / "sycl_worker.cpp").is_file())
        self.assertEqual(DD32_TOL, 1.0e-8)
        self.assertEqual(DD32_MIN_IMPROVEMENT, 20.0)


if __name__ == "__main__":
    unittest.main()
