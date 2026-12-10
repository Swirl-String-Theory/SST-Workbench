"""Package-relative paths for Ruban R0154 research v0.4.2."""

from __future__ import annotations

import os
from pathlib import Path

PKG = Path(__file__).resolve().parent
A002 = PKG.parent
OUT = A002 / "Outputs_Ruban" / "Ruban_R0154_Research_v0.4.2"
_env_out = os.environ.get("RUBAN_V042_ROOT")
if _env_out:
    OUT = Path(_env_out).resolve()

HISTORY = OUT / "history"
SOURCE_ARCHIVES = HISTORY / "source_archives"
IMMUTABLE_INPUTS = HISTORY / "immutable_inputs"
EXPECTED = HISTORY / "historical_expected_values"
OUTPUTS = OUT / "outputs"
MANIFESTS = OUT / "manifests"
PROVENANCE = OUT / "provenance"
REPORTING = OUT / "reporting"
CONTRACTS = REPORTING / "contracts"
DOCS = OUT / "docs"
CANDIDATES = OUT / "candidates"
NATIVE = PKG / "native"
VENDOR = PKG / "vendor"

OUTPUTS_RUBAN = A002 / "Outputs_Ruban"
V020_CERT = OUTPUTS_RUBAN / "Ruban_R0154_Ridgerunner_Certification_v0.2.0"
V030 = OUTPUTS_RUBAN / "Ruban_R0154_Ridgerunner_Research_v0.3.0"
V034 = OUTPUTS_RUBAN / "Ruban_R0154_Ridgerunner_Research_v0.3.4"
V035 = OUTPUTS_RUBAN / "Ruban_R0154_Research_v035"
V040 = OUTPUTS_RUBAN / "Ruban_R0154_Research_v040"
V041 = OUTPUTS_RUBAN / "Ruban_R0154_Research_v0.4.1"
V040_PKG = A002 / "ruban_research_v040"  # read-only reference
V041_PKG = A002 / "ruban_research_v041"  # read-only reference
V034_PKG = A002 / "ruban_research_v034"  # read-only thickness provenance

SST = A002.parents[2]
A088_ROOT = SST / "01_research" / "A_falsifiers" / "A088_Ruban_Hydrodynamic_Selection_Principle"
A088_V040 = A088_ROOT / "A088-v0.4.0"
A088_V041 = A088_ROOT / "A088-v0.4.1"
A088_V042 = A088_ROOT / "A088-v0.4.2"
ETG = SST / "04_tools" / "A_geometry" / "4_A004_EulerGenerator" / "EulerTrajectoryResolutionGenerator_v0.4.0"
FRAMEWORK = (
    SST
    / "06_templates"
    / "SST_Falsifier_Framework"
    / "SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV"
)
A076 = SST / "01_research" / "A_falsifiers" / "A076_finite_core_spectral_abc"
A080 = SST / "01_research" / "A_falsifiers" / "A080_Twisted_Torus_Euler" / "A080-v0.3.14"
APP07_SRC = SST / "05_apps" / "app_07_PDF_Diagnozer_Analyser_Visualizer" / "app_07-v0.2.1"
APP07 = OUT / "vendor" / "app07" / "app_07-v0.2.1"
if not APP07.is_dir() and APP07_SRC.is_dir():
    APP07 = APP07_SRC

PYTHON = Path(os.environ.get("RUBAN_V042_PYTHON", r"C:\Program Files\Python313\python.exe"))


def ensure_out_dirs() -> None:
    for p in (
        SOURCE_ARCHIVES,
        IMMUTABLE_INPUTS / "analytic_ruban",
        IMMUTABLE_INPUTS / "T05",
        IMMUTABLE_INPUTS / "secondary",
        EXPECTED,
        OUTPUTS / "independent_audit",
        OUTPUTS / "kernel",
        OUTPUTS / "hamiltonian",
        OUTPUTS / "discrete",
        OUTPUTS / "scans",
        OUTPUTS / "equilibrium",
        OUTPUTS / "dynamics",
        OUTPUTS / "stability",
        OUTPUTS / "euler",
        OUTPUTS / "backend",
        OUTPUTS / "gates",
        OUTPUTS / "figures",
        OUTPUTS / "contracts",
        OUTPUTS / "thickness",
        CANDIDATES,
        MANIFESTS,
        PROVENANCE,
        CONTRACTS,
        DOCS,
        REPORTING / "figures",
        NATIVE,
        VENDOR / "v034_thickness",
        VENDOR / "v030_fractional_kkt",
    ):
        p.mkdir(parents=True, exist_ok=True)
