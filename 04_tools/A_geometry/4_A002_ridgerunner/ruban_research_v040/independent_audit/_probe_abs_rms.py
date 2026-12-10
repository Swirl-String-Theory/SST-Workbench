import numpy as np

from ruban_research_v040.constants import HIST_THI_POLY_RUBAN, HIST_THI_POLY_T05
from ruban_research_v040.geometry.loaders import resolve_r512_analytic, resolve_t300
from ruban_research_v040.independent_audit.biot_savart_reference import (
    fixed_edge_samples,
    polygon_bs_velocity,
    scale_to_thickness,
)
from ruban_research_v040.independent_audit.projected_fit_reference import projected_normal_residual

ruban = resolve_r512_analytic()["points"]
t05 = resolve_t300()["points"]
r = scale_to_thickness(ruban, HIST_THI_POLY_RUBAN, HIST_THI_POLY_RUBAN)
t = scale_to_thickness(t05, HIST_THI_POLY_RUBAN, HIST_THI_POLY_T05)
delta = 0.05 * HIST_THI_POLY_RUBAN
hist = {"R": 0.12432806, "T": 0.73076853}
for gamma in [2.0, 2 * np.pi, 1.0, 4 * np.pi, np.pi, 2 * np.pi / np.pi]:
    for name, pts in [("R", r), ("T", t)]:
        samples, weights, tangents = fixed_edge_samples(pts, 64)
        vel = np.zeros_like(samples)
        for i0 in range(0, len(samples), 1024):
            i1 = min(len(samples), i0 + 1024)
            vel[i0:i1] = polygon_bs_velocity(pts, samples[i0:i1], delta, gamma=float(gamma))
        fit = projected_normal_residual(samples, vel, tangents, weights)
        h = hist[name]
        print(
            "gamma",
            gamma,
            name,
            "eps",
            fit["relative_normal_residual"],
            "abs",
            fit["absolute_normal_rms"],
            "err",
            abs(fit["absolute_normal_rms"] - h),
        )
