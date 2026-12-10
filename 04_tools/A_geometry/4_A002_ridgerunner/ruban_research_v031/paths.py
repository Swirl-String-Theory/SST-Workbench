"""Canonical paths for Ruban R0154 research v0.3.1."""

from __future__ import annotations

from pathlib import Path

A002 = Path(__file__).resolve().parents[1]
SST = A002.parents[2]
OUT = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.1"
V030 = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.0"
HIST = {
    "v020": A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Certification_v0.2.0",
    "v021": A002 / "Outputs_Ruban" / "Ruban_R0154_PolishRestart_v0.2.1",
    "v022": A002 / "Outputs_Ruban" / "Ruban_R0154_PolishContinue_v0.2.2",
    "v023": A002 / "Outputs_Ruban" / "Ruban_R0154_PolishContinue_v0.2.3",
    "v030": V030,
}
SEED_XYZ = HIST["v020"] / "inputs" / "centreline_raw_N512.xyz"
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
T05_FULL_VECT = (
    V030
    / "experiments"
    / "T05"
    / "full"
    / "rr"
    / "geom_t05.rr"
    / "geom_t05.final.vect"
)
T05_FULL_STRUTS = (
    V030
    / "experiments"
    / "T05"
    / "full"
    / "rr"
    / "geom_t05.rr"
    / "geom_t05.final.struts"
)
T05_PILOT_VECT = (
    V030
    / "experiments"
    / "T05"
    / "pilot"
    / "rr"
    / "geom_t05.rr"
    / "geom_t05.final.vect"
)
T05_PILOT_STRUTS = (
    V030
    / "experiments"
    / "T05"
    / "pilot"
    / "rr"
    / "geom_t05.rr"
    / "geom_t05.final.struts"
)
T05_SMOKE_VECT = (
    V030
    / "experiments"
    / "T05"
    / "smoke"
    / "rr"
    / "geom_t05.rr"
    / "geom_t05.final.vect"
)
T05_SMOKE_STRUTS = (
    V030
    / "experiments"
    / "T05"
    / "smoke"
    / "rr"
    / "geom_t05.rr"
    / "geom_t05.final.struts"
)
RR_EXE = Path(r"C:\workspace\projects\ridge-prefix\bin\ridgerunner_multithread.exe")
APP07 = SST / "05_apps" / "app_07_PDF_Diagnozer_Analyser_Visualizer" / "app_07-v0.2.1"
PYTHON313 = Path(r"C:\Program Files\Python313\python.exe")
ONEAPI_SETVARS = Path(r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat")
