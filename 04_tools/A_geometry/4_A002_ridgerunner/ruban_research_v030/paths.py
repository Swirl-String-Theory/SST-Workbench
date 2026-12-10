"""Canonical paths for Ruban R0154 research v0.3.0."""

from __future__ import annotations

from pathlib import Path

A002 = Path(__file__).resolve().parents[1]
SST = A002.parents[2]
OUT = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.0"
HIST = {
    "v020": A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Certification_v0.2.0",
    "v021": A002 / "Outputs_Ruban" / "Ruban_R0154_PolishRestart_v0.2.1",
    "v022": A002 / "Outputs_Ruban" / "Ruban_R0154_PolishContinue_v0.2.2",
    "v023": A002 / "Outputs_Ruban" / "Ruban_R0154_PolishContinue_v0.2.3",
}
SEED_XYZ = HIST["v020"] / "inputs" / "centreline_raw_N512.xyz"
SNAP_7272 = (
    HIST["v020"]
    / "native_rr"
    / "stageC_medium"
    / "geom_medium.rr"
    / "vectfiles"
    / "geom_medium.0007272.vect"
)
SNAP_7450 = (
    HIST["v020"]
    / "native_rr"
    / "stageC_medium"
    / "geom_medium.rr"
    / "vectfiles"
    / "geom_medium.0007450.vect"
)
V021_FINAL = (
    HIST["v021"]
    / "native_rr"
    / "polish_restart"
    / "geom_polish_restart.rr"
    / "geom_polish_restart.final.vect"
)
V021_STRUTS = (
    HIST["v021"]
    / "native_rr"
    / "polish_restart"
    / "geom_polish_restart.rr"
    / "geom_polish_restart.final.struts"
)
V022_FINAL = (
    HIST["v022"]
    / "native_rr"
    / "polish_continue"
    / "geom_polish_continue.rr"
    / "geom_polish_continue.final.vect"
)
V022_STRUTS = (
    HIST["v022"]
    / "native_rr"
    / "polish_continue"
    / "geom_polish_continue.rr"
    / "geom_polish_continue.final.struts"
)
V023_DUMP = (
    HIST["v023"]
    / "native_rr"
    / "polish_continue"
    / "geom_polish_continue.rr"
    / "geom_polish_continue.dump.vect"
)
BRANCH04 = (
    HIST["v020"]
    / "multistart"
    / "branch_04"
    / "rr"
    / "geom_branch_04.rr"
    / "geom_branch_04.final.vect"
)
BRANCH04_STRUTS = (
    HIST["v020"]
    / "multistart"
    / "branch_04"
    / "rr"
    / "geom_branch_04.rr"
    / "geom_branch_04.final.struts"
)
V020_AUDIT_XYZ = HIST["v020"] / "audit" / "centreline_polished.xyz"
V020_N600_STRUTS = (
    HIST["v020"] / "refinement" / "N600" / "rr" / "geom_n600.rr" / "geom_n600.final.struts"
)
RR_EXE = Path(r"C:\workspace\projects\ridge-prefix\bin\ridgerunner_multithread.exe")
APP07 = SST / "05_apps" / "app_07_PDF_Diagnozer_Analyser_Visualizer" / "app_07-v0.2.1"
