"""Frozen Canon v0.8.36 geometry gates and Gilbert references (MAIN Canon)."""

from __future__ import annotations

# SST Canon v0.8.36 MAIN — strict near-ideal profile (project acceptance thresholds).
CHI_KKT_MAX = 5.0e-3
EPS_ROP_MAX = 5.0e-4
EPS_MULTISTART_MAX = 2.0e-4
EPS_600_1200_MAX = 2.0e-4
EDGE_RATIO_MAX = 1.02
EDGE_CV_MAX = 5.0e-3

# Candidate (looser) residual gate from Canon snapshot text.
CAND_CHI_KKT_MAX = 1.0e-2
COARSE_CHI_KKT_MAX = 5.0e-2

# Brian Gilbert Fourier DB, D=1 (MAIN Canon).
GILBERT_ROP_D_3_1 = 16.371637
GILBERT_ROP_RAD_3_1 = 32.743274  # = 2 * Rop_D

# Standard Ridgerunner unit-diameter convention.
A_RR = 0.5
D_RR = 1.0

# Analytic Ruban seed parameters (dimensionless).
R0 = 1.0
R0_MINOR = 0.154
B0 = 0.154
N_SEED = 512

# Reference float64 coordinate-array SHA-256 from ruban_r0154_reference_report.json
SEED_SHA256_FLOAT64_LE = "5d916b2bfb7a9aed45b4ca607e7957625d95844a84994fd01378c714c2e00d17"

# Status ladder (Canon).
STATUS_SEED = "seed"
STATUS_RELAXED = "relaxed candidate"
STATUS_NEAR_IDEAL_CAND = "near-ideal candidate"
STATUS_STRICT = "strict near-ideal"
STATUS_CERTIFIED_SMOOTH = "certified smooth upper bound"
STATUS_TOPOLOGY_UNVERIFIED = "geometry-qualified-topology-unverified"

GATE_PASS = "PASS"
GATE_FAIL = "FAIL"
GATE_BLOCKED = "BLOCKED"
GATE_UNRESOLVED = "UNRESOLVED"
