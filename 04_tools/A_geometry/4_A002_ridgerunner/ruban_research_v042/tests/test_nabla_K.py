"""Tests for ∇K assembly."""

from __future__ import annotations

import numpy as np

from ruban_research_v042.geometry.loaders import sample_polygon
from ruban_research_v042.hamiltonian.augmented import validate_nabla_K_fd, vertex_kinetic_gradient


def test_nabla_K_fd_smoke():
    pts = sample_polygon(32, R0=1.0, r0=0.154)
    L = float(np.sum(np.linalg.norm(np.roll(pts, -1, axis=0) - pts, axis=1)))
    delta = 0.05 * L
    U = np.array([0.0, 0.0, 0.05])
    Om = np.array([0.01, 0.0, 0.0])
    g = vertex_kinetic_gradient(pts, delta, U, Om, order=2)
    assert g.shape == pts.shape
    fd = validate_nabla_K_fd(pts, delta, U, Om, h=1e-6, order=2, max_vertices=3)
    assert fd["max_rel_err"] is not None
    # loose smoke tolerance — DJ uses FD already
    assert fd["max_rel_err"] < 0.5
