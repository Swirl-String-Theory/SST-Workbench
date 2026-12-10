"""Tests for true thickness and matched-impulse identities."""

from __future__ import annotations

import math

import numpy as np

from ruban_research_v042.constants import B0_S3B_ELIGIBILITY_MAX
from ruban_research_v042.geometry.loaders import sample_polygon
from ruban_research_v042.geometry.ruban_analytics import (
    B0_eligibility_from_thi_over_LI,
    R0_for_matched_impulse,
    analytical_Iz,
    thickness_upper_bound,
)
from ruban_research_v042.hamiltonian.impulses import kelvin_impulse
from ruban_research_v042.thickness.true_thickness import method_b_thickness


def test_thickness_upper_bound_symmetry():
    assert abs(thickness_upper_bound(1.0, 0.2) - 0.2) < 1e-15
    assert abs(thickness_upper_bound(1.0, 0.8) - 0.2) < 1e-15


def test_B0_eligibility_matches_frozen():
    b = B0_eligibility_from_thi_over_LI(0.05)
    assert abs(b - B0_S3B_ELIGIBILITY_MAX) < 1e-6


def test_method_b_returns_thi_for_ruban():
    pts = sample_polygon(64, R0=1.0, r0=0.154)
    th = method_b_thickness(pts)
    assert th["Thi_p"] is not None
    assert th["Thi_p"] > 0
    assert th["Thi_p"] <= thickness_upper_bound(1.0, 0.154) + 0.05


def test_analytical_Iz_vs_polygonal():
    b0 = 0.154
    pts = sample_polygon(1024, R0=1.0, r0=b0)
    Iz = kelvin_impulse(pts)[2]
    ana = analytical_Iz(1.0, b0)
    assert abs(Iz - ana) / abs(ana) < 0.02


def test_R0_matched_impulse_positive():
    assert R0_for_matched_impulse(0.154) > 0
    assert R0_for_matched_impulse(0.85) > 0
