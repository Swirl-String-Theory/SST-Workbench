"""Canonical paths for Ruban R0154 research v0.3.2. Reads v0.3.0/v0.3.1; never writes them."""

from __future__ import annotations

from pathlib import Path

A002 = Path(__file__).resolve().parents[1]
SST = A002.parents[2]
OUT = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.2"
V031 = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.1"
V030 = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.0"
V020 = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Certification_v0.2.0"

SEED_XYZ = V020 / "inputs" / "centreline_raw_N512.xyz"
T05_FULL_VECT = (
    V030 / "experiments" / "T05" / "full" / "rr" / "geom_t05.rr" / "geom_t05.final.vect"
)
T05_FULL_STRUTS = (
    V030 / "experiments" / "T05" / "full" / "rr" / "geom_t05.rr" / "geom_t05.final.struts"
)
T05_FULL_THICKNESS_LOG = (
    V030 / "experiments" / "T05" / "full" / "rr" / "geom_t05.rr" / "logfiles" / "thickness.dat"
)
T05_FULL_MINRAD_LOG = (
    V030 / "experiments" / "T05" / "full" / "rr" / "geom_t05.rr" / "logfiles" / "minrad.dat"
)
E03_PILOT_RESULT = V031 / "experiments" / "E03" / "pilot" / "result.json"
E04_SMOKE_RESULT = V031 / "experiments" / "E04" / "smoke" / "result.json"
V031_EQUILIBRIUM = V031 / "experiments" / "equidistribution_experiments.json"

RR_EXE = Path(r"C:\workspace\projects\ridge-prefix\bin\ridgerunner_multithread.exe")
PYTHON313 = Path(r"C:\Program Files\Python313\python.exe")
ONEAPI_SETVARS = Path(r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat")
RIDGE_SRC = Path(r"C:\workspace\projects\ridgerunner\src")
NATIVE_DIR = Path(__file__).resolve().parent / "native"
NATIVE_EXE = NATIVE_DIR / "octrope_thickness.exe"
APP07 = SST / "05_apps" / "app_07_PDF_Diagnozer_Analyser_Visualizer" / "app_07-v0.2.1"
REPORT_CONTRACT = A002 / "Outputs_Ruban" / "Ruban_R0154_v0.3.2_report_contract.json"


def assert_readonly_parents(*paths: Path) -> None:
    """Refuse to treat a v0.3.0 or v0.3.1 output path as a write destination."""
    banned = {V030.resolve(), V031.resolve()}
    for path in paths:
        resolved = path.resolve()
        for root in banned:
            if resolved == root or root in resolved.parents:
                raise RuntimeError(f"refusing to write inside frozen outputs: {resolved}")
