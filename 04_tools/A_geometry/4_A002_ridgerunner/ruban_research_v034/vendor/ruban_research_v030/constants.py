"""Frozen Canon + v0.3.0 audit thresholds (declared before optimisation)."""

from __future__ import annotations

# SST Canon v0.8.36 MAIN — immutable for this campaign.
CHI_KKT_MAX = 5.0e-3
EPS_ROP_MAX = 5.0e-4
EPS_MULTISTART_MAX = 2.0e-4
EPS_600_1200_MAX = 2.0e-4
EDGE_RATIO_MAX = 1.02
EDGE_CV_MAX = 5.0e-3
GILBERT_ROP_RAD_3_1 = 32.743274

A_TARGET = 0.5
D_TARGET = 1.0

# Analytic Ruban seed.
R0 = 1.0
R0_MINOR = 0.154
B0 = 0.154
N_SEED = 512
SEED_SHA256_TEXT = "90efdb32b3d5cdb2ecbc82878ba81d79a76a98bdf7137e9a1c8929ef60c87a94"
SEED_SHA256_FLOAT64_LE = "5d916b2bfb7a9aed45b4ca607e7957625d95844a84994fd01378c714c2e00d17"

# Historical reproducibility targets (not new measurements).
HIST_FRAC_KKT_V021 = 0.0983892750
HIST_FRAC_KKT_V022 = 0.0781909044
HIST_NATIVE_CHI = {
    "v0.2.0": 0.997314,
    "v0.2.1": 0.0983893,
    "v0.2.2": 0.0781909,
    "v0.2.3_inherited": 0.0781909,
}
HIST_ROP = {
    "v0.2.0": 32.764039698,
    "v0.2.1": 32.763367,
    "v0.2.2": 32.762485,
}
HIST_PARENT_PATH = "0.482620 -> 0.0983893 -> 0.0781909 -> fatal/fallback"

# Supplementary v0.3.0 audit thresholds (frozen before optimisation).
FRAC_STRUT_DIST_ERR_MAX = 1.0e-6
INDEPENDENT_NATIVE_ABS_DIFF_MAX = 1.0e-5
FD_GRAD_REL_TOL = 1.0e-5
FD_GRAD_ABS_TOL = 1.0e-7
FD_STEP = 1.0e-7

# Continuation stop rules (historical).
RESIDUAL_WORSEN_FRAC = 0.20
STALL_IMPROVE_FRAC_ABOVE_CAND = 0.10
STALL_IMPROVE_FRAC_NEAR_TARGET = 0.05
CHI_CANDIDATE = 5.0e-2
NEAR_TARGET_RANGE = (5.0e-3, 5.0e-2)  # declared before execution

# Phase B budgets (registered before execution).
BUDGET_SMOKE_STEPS = 100
BUDGET_SMOKE_MIN = 2
BUDGET_PILOT_STEPS = 2000
BUDGET_PILOT_MIN = 10
BUDGET_FULL_STEPS = 15000
BUDGET_FULL_MIN = 45

GATE_PASS = "PASS"
GATE_FAIL = "FAIL"
GATE_BLOCKED = "BLOCKED"
GATE_UNRESOLVED = "UNRESOLVED"
