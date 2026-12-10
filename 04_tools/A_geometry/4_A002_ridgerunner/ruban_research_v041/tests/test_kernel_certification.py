"""H01 kernel certification unit tests."""

from __future__ import annotations

import math

import numpy as np
import pytest

from ruban_research_v041.constants import GAMMA_NORM, KERNEL_SEG_REL_ERR_MAX, SCALE_COVARIANCE_EV_MAX
from ruban_research_v041.geometry.loaders import circular_ring, sample_polygon
from ruban_research_v041.independent_audit.biot_savart_reference import (
    analytic_segment_velocity,
    gauss_legendre_segment_velocity,
    polygon_bs_velocity,
)
from ruban_research_v041.kernel.analytical_segment import (
    analytic_segment_velocity_boxed,
    polygon_bs_velocity_iut,
)


def test_independent_audit_does_not_import_iut_kernel():
    import ruban_research_v041.independent_audit.biot_savart_reference as ref
    import ruban_research_v041.independent_audit.projected_fit_reference as fit

    assert "ruban_research_v041.kernel" not in getattr(ref, "__file__", "")
    src = open(ref.__file__, encoding="utf-8").read()
    assert "ruban_research_v041.kernel" not in src
    assert "hydro.projected_fit" not in src
    src2 = open(fit.__file__, encoding="utf-8").read()
    assert "ruban_research_v041.kernel" not in src2


def test_straight_segment_vs_quadrature():
    origin = np.array([0.0, 0.0, 0.0])
    edge = np.array([1.0, 0.0, 0.0])
    query = np.array([0.5, 0.2, 0.0])
    delta = 0.05
    a = analytic_segment_velocity(origin, edge, query, delta).reshape(3)
    q = gauss_legendre_segment_velocity(origin, edge, query, delta, order=64)
    rel = float(np.linalg.norm(a - q) / (np.linalg.norm(q) + 1e-30))
    assert rel <= KERNEL_SEG_REL_ERR_MAX


def test_iut_matches_reference_segment():
    origin = np.array([0.1, -0.2, 0.3])
    end = origin + np.array([0.7, 0.1, -0.2])
    query = np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0], origin + 0.01 * (end - origin)])
    delta = 0.03
    edge = end - origin
    ref = (GAMMA_NORM / (4.0 * math.pi)) * analytic_segment_velocity(origin, edge, query, delta)
    iut = analytic_segment_velocity_boxed(origin, end, query, delta, gamma=GAMMA_NORM)
    rel = float(np.linalg.norm(ref - iut) / (np.linalg.norm(ref) + 1e-30))
    assert rel <= 1e-10


def test_zero_length_rejected():
    with pytest.raises(ValueError):
        analytic_segment_velocity_boxed(np.zeros(3), np.zeros(3), np.zeros(3), 0.1)


def test_orientation_reversal():
    a = np.array([0.0, 0.0, 0.0])
    b = np.array([1.0, 0.0, 0.0])
    q = np.array([0.5, 0.25, 0.0])
    delta = 0.05
    v_ab = analytic_segment_velocity_boxed(a, b, q, delta)
    v_ba = analytic_segment_velocity_boxed(b, a, q, delta)
    # Reversed orientation reverses the induced velocity
    assert np.allclose(v_ab, -v_ba, rtol=1e-10, atol=1e-14)


def test_collinear_subdivision():
    a = np.array([0.0, 0.0, 0.0])
    c = np.array([2.0, 0.0, 0.0])
    mid = 0.5 * (a + c)
    q = np.array([1.0, 0.3, 0.1])
    delta = 0.04
    v_full = analytic_segment_velocity_boxed(a, c, q, delta)
    v_sum = analytic_segment_velocity_boxed(a, mid, q, delta) + analytic_segment_velocity_boxed(mid, c, q, delta)
    rel = float(np.linalg.norm(v_full - v_sum) / (np.linalg.norm(v_full) + 1e-30))
    assert rel <= KERNEL_SEG_REL_ERR_MAX


def test_translation_invariance_difference():
    # Velocity field translates with the configuration for relative vectors.
    pts = sample_polygon(64)
    shift = np.array([3.0, -2.0, 1.5])
    q = pts[0] + np.array([0.01, 0.02, -0.01])
    delta = 0.1
    v0 = polygon_bs_velocity_iut(pts, q, delta)
    v1 = polygon_bs_velocity_iut(pts + shift, q + shift, delta)
    assert np.allclose(v0, v1, rtol=1e-10, atol=1e-12)


def test_scale_covariance_ring():
    ring = circular_ring(128, radius=1.0)["points"]
    q0, _, _ = __import__(
        "ruban_research_v041.independent_audit.biot_savart_reference", fromlist=["fixed_edge_samples"]
    ).fixed_edge_samples(ring, 2)
    delta = 0.05
    v1 = polygon_bs_velocity(ring, q0, delta)
    for s in (0.1, 0.5, 2.0, 10.0):
        vs = polygon_bs_velocity(s * ring, s * q0, s * delta)
        ev = float(np.linalg.norm(s * vs - v1) / (np.linalg.norm(v1) + 1e-30))
        assert ev <= SCALE_COVARIANCE_EV_MAX, (s, ev)


def test_circular_ring_axial_symmetry_smoke():
    ring = circular_ring(64, radius=1.0)["points"]
    # On-axis point should have axial velocity (approx along z=0 plane => mainly along axis of ring = z)
    # Ring in xy-plane: center velocity along z? Actually for ring in xy, velocity at center is along z=0... wait
    # Circular ring in xy-plane: Biot-Savart at center is along +z.
    center = np.array([[0.0, 0.0, 0.0]])
    v = polygon_bs_velocity_iut(ring, center, delta=0.05)
    assert abs(v[0, 0]) < 1e-8 and abs(v[0, 1]) < 1e-8
    assert v[0, 2] > 0
