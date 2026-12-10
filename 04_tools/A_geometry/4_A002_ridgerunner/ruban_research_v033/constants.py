"""Frozen Canon + v0.3.3 numerical tolerances (declared before optimisation)."""

from __future__ import annotations

# SST Canon v0.8.36 MAIN — immutable.
CHI_KKT_MAX = 5.0e-3
EPS_ROP_MAX = 5.0e-4
EPS_MULTISTART_MAX = 2.0e-4
EPS_600_1200_MAX = 2.0e-4
EDGE_RATIO_MAX = 1.02
EDGE_CV_MAX = 5.0e-3
GILBERT_ROP_RAD_3_1 = 32.743274
A_TARGET = 0.5
D_TARGET = 1.0
LAMBDA_STIFFNESS = 1.0

# Historical regression targets (not new measurements).
HIST_CHI_T05_FULL = 0.004990198460098978
HIST_NATIVE_T05_FULL = 0.0049902
HIST_THI_RUBAN_FULL = 0.15396231608079675
HIST_THI_T05_FULL = 0.49999577777358456
HIST_S_E04_SMOKE = 2.287428407093086

# --- Frozen separate tolerances (amendment 3) ---
TOL_CONTACT_ACTIVATION_REL = 1.0e-6  # relative diameter/radius gap; fixed before ladder
TOL_NATIVE_INDEP_AGREE_ABS = 1.0e-7  # thickness/method agreement (not feasibility)
TOL_FLOAT64_UNCERTAINTY = 1.0e-12
TOL_PRIMAL_FEAS_REL = 1.0e-8
TOL_DUAL_FEAS = 1.0e-12  # lambda >= -tol
TOL_COMPLEMENTARY_SLACK_REL = 1.0e-6  # |lambda * g_hat| / (1+|lambda|)
TOL_GRAD_REL = 1.0e-5
TOL_GRAD_ABS = 1.0e-7
FD_STEP = 1.0e-7

# Active-set sensitivity ladder (preregistered; do not pick by min chi).
ACTIVE_SET_TOL_LADDER = (0.0, 1e-8, 1e-7, 1e-6, 5e-6, 1e-5, 5e-5, 1e-4)

# Near-active band (dimensionless gap).
NEAR_ACTIVE_REL = 1.0e-4

# Hydro acceptance (amendment 7) — frozen before runs.
HYDRO_SEGMENT_REL_ERR_MAX = 1.0e-10
HYDRO_EV_SCALE_MAX = 1.0e-8
HYDRO_VQ_REL_ERR_MAX = 1.0e-2
HYDRO_EPS_ABS_ERR_MAX = 1.0e-3
HYDRO_EPS_REL_ERR_MAX = 1.0e-2
HYDRO_DELTA_OVER_THI = (0.025, 0.05, 0.10, 0.20)
HYDRO_QUAD_ORDERS = (2, 4, 8, 16, 32)
HYDRO_ANALYTIC_NQ = (512, 1024, 2048, 4096)
HYDRO_NE_LADDER = (300, 600, 1200, 2400)
HYDRO_WALL_CLOCK_BUDGET_S = 2 * 3600  # separate from geometry 6h
BACKEND_WALL_CLOCK_BUDGET_S = 30 * 60

# Geometry budgets.
BUDGET_SMOKE_STEPS = 100
BUDGET_SMOKE_MIN = 2
BUDGET_PILOT_STEPS = 2000
BUDGET_PILOT_MIN = 10
BUDGET_FULL_STEPS = 15000
BUDGET_FULL_MIN = 45
GEOMETRY_WALL_CLOCK_BUDGET_S = 6 * 3600
MAX_FULL_POLISH = 2
MAX_N600_EXPLORATORY = 1
PROMOTION_JOINT_SCORE_IMPROVE_FRAC = 0.10

# Redistribution.
REDIST_ALPHA_LADDER = (1.0, 0.5, 0.25, 0.125, 0.0625)
REDIST_TRUST_ETA = 0.25  # ||dX_i|| <= eta * mean_edge
REDIST_MAX_DLEN_FRAC = 1.0e-4  # max permitted relative length increase

# EqMultiplier ladder.
EQMULT_LADDER = (0.0, 0.01, 0.05, 0.10, 0.25, 0.50, 1.0)
EQMULT_DECAY_SCHEDULE = (0.25, 0.125, 0.0625, 0.03125, 0.015625, 0.0)

GATE_PASS = "PASS"
GATE_FAIL = "FAIL"
GATE_BLOCKED = "BLOCKED"
GATE_UNRESOLVED = "UNRESOLVED"
EXEC_EXECUTED = "EXECUTED"
EXEC_NOT_EXECUTED = "NOT_EXECUTED"
EXEC_FAILED = "FAILED_EXECUTION"
EXEC_INHERITED = "INHERITED"
EXEC_CONFIG_DIFFERS = "EXECUTED_CONFIGURATION_DIFFERS"

CONTACT_FILE_MISSING = "CONTACT_FILE_MISSING"
CONTACT_INVALID = "INVALID"
CONTACT_VALID_EMPTY = "VALID_EMPTY"
CONTACT_DETECTED = "CONTACTS_DETECTED"
CONTACT_COMPLETENESS_UNRESOLVED = "COMPLETENESS_UNRESOLVED"

OBJECTIVE_ORIGINAL = "original_length"
OBJECTIVE_NATIVE_COMBINED = "native_combined_force"
MODE_CHECKPOINT = "CHECKPOINT_CONTINUATION"
MODE_RESTART = "INDEPENDENT_RESTART"

# LIA core-radius convention. Distinct from polygonal thickness.
# Frozen before hydro runs. A similarity of factor s uses R0 = s * LIA_R0_ABSOLUTE.
# Protocol B sets delta from delta/L. Protocol C sets delta from delta/Thi of that
# same curve. One representation's Thi is never inserted into another.
LIA_R0_ABSOLUTE = 1.0
LIA_R0_CONVENTION = (
    "R0_absolute=1 on the curve as stored; similarity s uses R0=s*R0_absolute; "
    "protocol B uses delta/L; protocol C uses delta/Thi of the same curve; "
    "Thi is not copied across representations"
)
HYDRO_PRIMARY_DELTA_RATIO = 0.05

# Promotion uncertainty, frozen before optimisation. A Pareto step inside this
# band is not promoted.
PROMOTION_CHI_ABS = TOL_NATIVE_INDEP_AGREE_ABS
PROMOTION_EDGE_ABS = 1.0e-8

VERSION = "0.3.3"
SCHEMA = "SST-RUBAN-R0154-RESEARCH-v0.3.3"
