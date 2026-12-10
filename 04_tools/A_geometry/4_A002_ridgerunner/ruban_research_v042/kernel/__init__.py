"""Production IUT kernels for 0.4.1 (must not be imported by independent_audit)."""

from ruban_research_v042.kernel.analytical_segment import (
    analytic_segment_velocity_boxed,
    polygon_bs_velocity_iut,
)

__all__ = ["analytic_segment_velocity_boxed", "polygon_bs_velocity_iut"]
