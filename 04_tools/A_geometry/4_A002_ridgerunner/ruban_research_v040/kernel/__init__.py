"""Production IUT kernels for v0.4.0 (must not be imported by independent_audit)."""

from ruban_research_v040.kernel.analytical_segment import (
    analytic_segment_velocity_boxed,
    polygon_bs_velocity_iut,
)

__all__ = ["analytic_segment_velocity_boxed", "polygon_bs_velocity_iut"]
