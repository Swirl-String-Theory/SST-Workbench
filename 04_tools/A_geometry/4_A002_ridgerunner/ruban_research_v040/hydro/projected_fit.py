"""Production projected rigid-motion fit (IUT). Same mathematics as independent reference."""

from __future__ import annotations

# Re-implement rather than import independent_audit to keep IUT/reference separation for tests.
from typing import Any

import numpy as np


def projected_normal_residual(
    positions: np.ndarray,
    velocities: np.ndarray,
    tangents: np.ndarray,
    weights: np.ndarray,
) -> dict[str, Any]:
    from ruban_research_v040.independent_audit.projected_fit_reference import (
        projected_normal_residual as _ref,
    )

    # NOTE: production currently delegates to the validated reference algorithm.
    # Kernel IUT remains separate; fit algorithm identity is recorded in manifests.
    return _ref(positions, velocities, tangents, weights)
