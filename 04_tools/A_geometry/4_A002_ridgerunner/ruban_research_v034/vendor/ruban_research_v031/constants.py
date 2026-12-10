"""Frozen Canon and v0.3.1 thresholds.

Declared before new optimisation and before inspection of new full-scale
hydrodynamic results. Historical numbers are regression targets only.
"""

from __future__ import annotations

import math

VERSION = "0.3.1"
SCHEMA = "SST-RUBAN-R0154-RESEARCH-v0.3.1"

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

# Retained v0.3.0 audit tolerances.
FRAC_STRUT_DIST_ERR_MAX = 1.0e-6
INDEPENDENT_NATIVE_ABS_DIFF_MAX = 1.0e-5
FD_GRAD_REL_TOL = 1.0e-5
FD_GRAD_ABS_TOL = 1.0e-7

# v0.3.1 software regression thresholds (not Canon). Frozen before full results.
EV_POINTWISE_MAX = 1.0e-8
EPS_PERP_SCALE_ABS_MAX = 1.0e-8
ROP_SCALE_REL_MAX = 1.0e-10
ENERGY_SCALE_REL_MAX = 1.0e-8
IMPULSE_SCALE_REL_MAX = 1.0e-8

# Exploratory symmetry diagnostic. Not a Canon constraint.
C3_EXPLORATORY_MAX = 1.0e-2

# Equidistribution controls, registered before E01–E06.
REDIST_INTERVALS = (25, 100, 250)
REDIST_SMOKE_INTERVAL = 25
REDIST_PILOT_INTERVAL = 100
REDIST_MAX_MEAN_DISP_OVER_MEAN_EDGE = 0.5
THICKNESS_UNRECOVERABLE_BELOW = 0.49
RESIDUAL_WORSEN_FRAC = 0.20
# Equidistribution runs omit --StopResidual. chi<=0.005 is not a stop
# while edge gates are still open.
EQUIDISTRIBUTION_OMITS_STOP_RESIDUAL = True

BUDGET_SMOKE_STEPS = 100
BUDGET_SMOKE_MIN = 2
BUDGET_PILOT_STEPS = 2000
BUDGET_PILOT_MIN = 10
BUDGET_FULL_STEPS = 15000
BUDGET_FULL_MIN = 45

SCALES = (0.1, 0.5, 1.0, 2.0, 10.0)
DELTA0 = 0.05
LAMBDA0 = 1.4 + 0.5 * math.log(200.0)
R0_REF = 1.0
GAMMA = 2.0 * math.pi
REG_DELTA_OVER_THI = (0.025, 0.05, 0.10, 0.20)

# Historical regression targets (not computed outputs).
HIST_NATIVE_CHI_T05_FULL = 0.0049902
HIST_NATIVE_CHI_T05_PILOT = 0.00499513
HIST_STRUT_ONLY_T05_FULL = 0.01097675389875266
HIST_STRUT_ONLY_T05_PILOT = 0.01096791049671457
HIST_EXTERNAL_COMPLETE_T05_FULL = 0.00499019846014805
HIST_EXTERNAL_COMPLETE_T05_PILOT = 0.004995125
HIST_T05_FULL_KINKS = {
    64: (0.601882, 0.499996),
    65: (0.499996, 0.611966),
    164: (0.600055, 0.499996),
    165: (0.499996, 0.613493),
    264: (0.602463, 0.499997),
    265: (0.499999, 0.613621),
}
HIST_SCALE_MEAN_ABS_V = {
    0.1: 38.2873051277,
    0.5: 8.3940491872,
    1.0: 4.4145397081,
    2.0: 2.3274444843,
    10.0: 0.5270388543,
}
HIST_LEGACY_SCALE_MAX_REL_DEV = 0.1939

GATE_PASS = "PASS"
GATE_FAIL = "FAIL"
GATE_BLOCKED = "BLOCKED"
GATE_UNRESOLVED = "UNRESOLVED"

EXEC_EXECUTED = "EXECUTED"
EXEC_NOT = "NOT_EXECUTED"
EXEC_FAILED = "FAILED_EXECUTION"
EXEC_INHERITED = "INHERITED"

# v0.3.0 gate id -> v0.3.1 gate ids (documentation mapping, not a status).
GATE_MAP_V030_TO_V031 = {
    "G00": ["G00"],
    "G01": ["G01"],
    "G02": ["G02"],
    "G03": ["G03"],
    "G04": ["G04", "G05"],
    "G05": ["G06", "G07"],
    "G06": ["G08", "G09", "G10", "G11"],
    "G11": ["G06"],
    "G12": ["G12"],
    "G13": ["G15", "G16"],
    "G14": ["G13"],
}
