"""Package-relative paths for Ruban R0154 research v0.3.5."""

from __future__ import annotations

import os
from pathlib import Path

PKG = Path(__file__).resolve().parent
A002 = PKG.parent
# Development layout: package under A002; runnable export under Outputs_Ruban.
OUT = A002 / "Outputs_Ruban" / "Ruban_R0154_Research_v035"
# Allow override when running from a clean-room unpack of the export tree.
_env_out = os.environ.get("RUBAN_V035_ROOT")
if _env_out:
    OUT = Path(_env_out).resolve()

# Prefer package living inside OUT when present (self-contained export).
if (OUT / "ruban_research_v035").is_dir() and not (PKG.parent.name == "4_A002_ridgerunner"):
    pass

HISTORY = OUT / "history"
SOURCE_ARCHIVES = HISTORY / "source_archives"
IMMUTABLE_INPUTS = HISTORY / "immutable_inputs"
EXPECTED = HISTORY / "historical_expected_values"
OUTPUTS = OUT / "outputs"
MANIFESTS = OUT / "manifests"
PROVENANCE = OUT / "provenance"
REPORTING = OUT / "reporting"
CONTRACTS = REPORTING / "contracts"
NATIVE = PKG / "native"
VENDOR = PKG / "vendor"

# Immutable prior campaign roots (read-only during development; copied into SELF_CONTAINED).
OUTPUTS_RUBAN = A002 / "Outputs_Ruban"
V020_CERT = OUTPUTS_RUBAN / "Ruban_R0154_Ridgerunner_Certification_v0.2.0"
V030 = OUTPUTS_RUBAN / "Ruban_R0154_Ridgerunner_Research_v0.3.0"
V031 = OUTPUTS_RUBAN / "Ruban_R0154_Ridgerunner_Research_v0.3.1"
V032 = OUTPUTS_RUBAN / "Ruban_R0154_Ridgerunner_Research_v0.3.2"
V033 = OUTPUTS_RUBAN / "Ruban_R0154_Ridgerunner_Research_v0.3.3"
V034 = OUTPUTS_RUBAN / "Ruban_R0154_Ridgerunner_Research_v0.3.4"

SST = A002.parents[2]
APP07_SRC = SST / "05_apps" / "app_07_PDF_Diagnozer_Analyser_Visualizer" / "app_07-v0.2.1"
APP07 = OUT / "vendor" / "app07" / "app_07-v0.2.1"
if not APP07.is_dir() and APP07_SRC.is_dir():
    APP07 = APP07_SRC

SEED_CANDIDATES = [
    Path(r"C:\Users\oscar\Downloads\Ruban_R1_r0154_fixed_v0.1.0 (1).zip"),
    Path(r"C:\Users\oscar\Downloads\Ruban_R1_r0154_fixed_v0.1.0.zip"),
    Path(
        r"C:\workspace\projects\KnotQuest\docs\KnotFont-Unified-v0.3.6"
        r"\source_geometry\Ruban_R1_r0154_fixed_v0.1.0.zip"
    ),
]

PYTHON = Path(os.environ.get("RUBAN_V035_PYTHON", r"C:\Program Files\Python313\python.exe"))


def ensure_out_dirs() -> None:
    for p in (
        SOURCE_ARCHIVES,
        IMMUTABLE_INPUTS,
        EXPECTED,
        OUTPUTS / "history_verified",
        OUTPUTS / "history_recomputed",
        OUTPUTS / "history_native_replay",
        OUTPUTS / "independent_audit",
        OUTPUTS / "geometry_final",
        OUTPUTS / "gates",
        OUTPUTS / "figures",
        MANIFESTS,
        PROVENANCE,
        CONTRACTS,
        REPORTING / "historical_reports",
        REPORTING / "regenerated_reports",
        REPORTING / "consolidated_report",
        REPORTING / "figures",
    ):
        p.mkdir(parents=True, exist_ok=True)
