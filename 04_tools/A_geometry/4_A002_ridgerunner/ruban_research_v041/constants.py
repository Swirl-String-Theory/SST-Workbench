"""Frozen numerical contracts for Ruban R0154 Research 0.4.1 (declared before execution)."""

from __future__ import annotations

import math

VERSION = "0.4.1"
PACKAGE_ID = "ruban_research_v041"
MODEL_PRIMARY = "H_BS_ROSENHEAD"
GAMMA_NORM = 2.0 * math.pi
RHO_F_NORM = 1.0

# Immutable geometry identity targets
SEED_XYZ_SHA256 = "90efdb32b3d5cdb2ecbc82878ba81d79a76a98bdf7137e9a1c8929ef60c87a94"
T05_VECT_SHA256 = "b2d6737fad1130a2f9ff66de06ef891879ffa12c6d42b3cc4277b753f17f4ef4"
SEED_ZIP_SHA256 = "313ce2f4e29f58282acef85f229fbeaf003da4eada8a9550b441cb4cc65275d0"

HIST_L_CONTINUOUS = 12.901027102560342
HIST_L_N512 = 12.900656568778572
HIST_THI_POLY_RUBAN = 0.15396231608079675
HIST_THI_POLY_T05 = 0.49999577777358456
HIST_ROP_POLY_RUBAN = 83.7910009226
HIST_ROP_POLY_T05 = 32.7532343899
HIST_R0 = 1.0
HIST_R_AMP = 0.154
HIST_P, HIST_Q, HIST_N = 2, 3, 512

# Historical external audit regression targets (untrusted until recomputed).
PROTOCOL_B_EPS = {
    1: {"ruban": 0.08248710, "t05": 0.19640862},
    2: {"ruban": 0.08328739, "t05": 0.19681634},
    4: {"ruban": 0.083486113, "t05": 0.196918128},
    8: {"ruban": 0.083535711, "t05": 0.196943565},
    16: {"ruban": 0.083548106, "t05": 0.196949924},
}
PROTOCOL_C_EPS = {
    1: {"ruban": 0.07994986, "t05": 0.30602850},
    2: {"ruban": 0.07925851, "t05": 0.30273276},
    4: {"ruban": 0.08048102, "t05": 0.30159205},
    8: {"ruban": 0.083423394, "t05": 0.302067053},
    16: {"ruban": 0.084759019, "t05": 0.302258891},
    32: {"ruban": 0.085128968, "t05": 0.302311030},
    64: {"ruban": 0.085223509, "t05": 0.302324321},
}
PROTOCOL_B_M16_RATIO = 2.357324
PROTOCOL_C_M64_RATIO = 3.547429
PROTOCOL_C_M64_ABS_RMS = {"ruban": 0.12432806, "t05": 0.73076853}
PROTOCOL_DELTA_OVER_L = 0.05
PROTOCOL_DELTA_OVER_THI = 0.05
# Frozen historical regression tolerance (absolute on rounded ε targets).
CHAT_AUDIT_EPS_ABS_TOL = 1.0e-6
CHAT_AUDIT_RATIO_ABS_TOL = 1.0e-5
CHAT_AUDIT_ABS_RMS_TOL = 1.0e-6

# Regularisation ladders
ETA_L_LADDER = (0.025, 0.05, 0.10, 0.20)
ETA_A_LADDER = (0.025, 0.05, 0.10, 0.20)
M_LADDER = (1, 2, 4, 8, 16, 32, 64)

# Kernel / FD numerical research thresholds (not SST Canon).
KERNEL_SEG_REL_ERR_MAX = 1.0e-10
SCALE_COVARIANCE_EV_MAX = 1.0e-8
FD_REL_ERR_MAX = 1.0e-5
FD_ABS_DIMLESS_MAX = 1.0e-7
FD_H_OVER_L = (1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8)
EVAL_CONV_ABS = 1.0e-3
EVAL_CONV_REL = 0.01

# Relative-equilibrium / dynamics proposed research criteria
RE_EPS_MAX = 1.0e-3
RE_ABS_RMS_DIMLESS_MAX = 1.0e-3
DRIFT_EH_MAX = 1.0e-4
DRIFT_EI_MAX = 1.0e-4
DRIFT_EJ_MAX = 1.0e-4
SHAPE_ERR_TAU1_MAX = 1.0e-3
SHAPE_ERR_TAU10_MAX = 1.0e-2
G_MAX_FT_MAX = 10.0

# GPU parity proposed thresholds
GPU_F64_VEL_REL = 1.0e-8
GPU_F64_EPS_ABS = 1.0e-7
GPU_F32_VEL_REL = 1.0e-4
GPU_F32_EPS_ABS = 1.0e-4

# Budget caps (seconds)
BUDGET_STATIC_S = 2 * 3600
BUDGET_GPU_S = 2 * 3600
BUDGET_HAMILTONIAN_S = 2 * 3600
BUDGET_RE_SEARCH_S = 4 * 3600
BUDGET_FILAMENT_EVOL_S = 6 * 3600
BUDGET_PERTURB_S = 4 * 3600
BUDGET_EULER_S = 6 * 3600
BUDGET_TOTAL_S = 26 * 3600

# Gate / hypothesis enums
GATE_PASS = "PASS"
GATE_FAIL = "FAIL"
GATE_BLOCKED = "BLOCKED"
GATE_UNRESOLVED = "UNRESOLVED"
HYP_SUPPORTED = "SUPPORTED_WITHIN_SCOPE"
HYP_CONTRADICTED = "CONTRADICTED_WITHIN_SCOPE"
HYP_UNRESOLVED = "UNRESOLVED"

# SST Canon constants (v0.8.36 MAIN) — for H9 only; not fitting targets.
V_CIRC = 1.09384563e6  # m/s
R_C = 1.40897017e-15  # m
RHO_F_SST = 7.0e-7  # kg/m^3
RHO_CORE = 3.8934358266918687e18  # kg/m^3

# Protocol I freeze (matched |I| magnitude; δ via matched-length convention on scaled curves)
PROTOCOL_I_DELTA_OVER_L = 0.05
PROTOCOL_I_SCALE_MODE = "match_kelvin_impulse_magnitude_to_ruban"

# B0 family scan (extended for S1/S2/S3)
B0_SCAN = (0.08, 0.12, 0.154, 0.18, 0.22, 0.30)
B0_SCAN_EXTENDED = (0.01, 0.02, 0.04, 0.06, 0.08, 0.12, 0.154, 0.18, 0.22, 0.30)
FOURIER_K_LADDER = (8, 16, 32)
NG_LADDER = (128, 256, 512)
DT_TAU_LADDER = (1e-3, 5e-4, 2.5e-4)
TAU_SMOKE = 0.1
TAU_PILOT = 1.0
TAU_EXTENDED = 10.0
TAU_LONG = 100.0
PERTURB_AMPLITUDES = (1e-5, 1e-4, 1e-3, 1e-2)
RANDOM_SEED = 20261210

# --- v0.4.1 frozen contracts (before execution) ---
AUDIT_THICKNESS_REF = 0.5  # independent audit a_* for abs RMS
EXPECTED_ABS_RMS_SCALE = AUDIT_THICKNESS_REF / HIST_THI_POLY_RUBAN  # ~3.247548
PROTOCOL_C_M64_ABS_RMS_AT_THI_RUBAN = {"ruban": 0.403761338, "t05": 2.373205833}
PROTOCOL_C_ETA025_M64_RUBAN = 0.0886749196
PROTOCOL_C_ETA025_M128_RUBAN = 0.0888069910
HIST_DH_PROXY = 4.852678012771477
HIST_DH_CORRECTED = 4.86367917188225
HIST_DH_GL = {
    2: 4.863681180866732,
    4: 4.863679171878268,
    8: 4.863679171882248,
    16: 4.863679171882248,
    32: 4.863679171882246,
}
# S3 nondegeneracy (screening assumptions, not SST core laws)
THI_OVER_LI_MIN = 0.05
Q_MAX_LADDER = (0.10, 0.20)
# Discrete A_h rank tolerance (frozen before inspecting results)
AH_RANK_REL_TOL = 1.0e-10
AH_RANK_ABS_TOL = 1.0e-12
# DD32 parity (frozen before GPU results)
DD32_VEL_REL = 5.0e-4
DD32_EPS_ABS = 5.0e-4
# v0.4.1 budget caps (seconds)
BUDGET_A_S = 1 * 3600
BUDGET_B_S = 2 * 3600
BUDGET_C_S = 3 * 3600
BUDGET_D_S = 3 * 3600
BUDGET_E_S = 6 * 3600
BUDGET_F_S = 4 * 3600
BUDGET_G_S = 3 * 3600
BUDGET_H_S = 3 * 3600
BUDGET_I_S = 6 * 3600
BUDGET_V041_TOTAL_S = 31 * 3600
GRADIENT_GL_ORDERS = (2, 4, 8, 16, 32)
