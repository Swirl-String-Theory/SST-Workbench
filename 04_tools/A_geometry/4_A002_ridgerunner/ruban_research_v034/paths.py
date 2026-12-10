"""Canonical paths for Ruban R0154 research v0.3.4."""

from __future__ import annotations

import json
from pathlib import Path

A002 = Path(__file__).resolve().parents[1]
SST = A002.parents[2]
PKG = Path(__file__).resolve().parent
OUT = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.4"
V033 = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.3"
V032 = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.2"
V031 = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.1"
V030 = A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.0"
HIST = {
    "v020": A002 / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Certification_v0.2.0",
    "v030": V030,
    "v031": V031,
    "v032": V032,
    "v033": V033,
}
SEED_XYZ = HIST["v020"] / "inputs" / "centreline_raw_N512.xyz"
T05_FULL_VECT = (
    V030 / "experiments" / "T05" / "full" / "rr" / "geom_t05.rr" / "geom_t05.final.vect"
)
T05_FULL_STRUTS = (
    V030 / "experiments" / "T05" / "full" / "rr" / "geom_t05.rr" / "geom_t05.final.struts"
)
T05_FULL_THICKNESS_LOG = (
    V030 / "experiments" / "T05" / "full" / "rr" / "geom_t05.rr" / "logfiles" / "thickness.dat"
)
T05_FULL_RESIDUAL_LOG = (
    V030 / "experiments" / "T05" / "full" / "rr" / "geom_t05.rr" / "logfiles" / "residual.dat"
)
E03_PILOT_RESULT = V031 / "experiments" / "E03" / "pilot" / "result.json"
E04_SMOKE_RESULT = V031 / "experiments" / "E04" / "smoke" / "result.json"
E03_SEARCH = V031 / "experiments" / "E03"
E04_SEARCH = V031 / "experiments" / "E04"
# Inherited v0.3.3 joint rows that used the wrong binary/parent.
V033_JOINTS = V033 / "experiments" / "joints.json"
RR_EXE = Path(r"C:\workspace\projects\ridge-prefix\bin\ridgerunner_multithread.exe")
RR_SRC = Path(r"C:\workspace\projects\ridgerunner")
RR_MAIN_SRC = RR_SRC / "src" / "ridgerunner_main.c"
NATIVE_DIR = PKG / "native"
NATIVE_THICKNESS_EXE = NATIVE_DIR / "octrope_thickness.exe"
EQMULT_PATCH_EXE = NATIVE_DIR / "ridgerunner_multithread_sst_eqmult_v033.exe"
EQMULT_PATCH_SRC = NATIVE_DIR / "rr_src_patch" / "ridgerunner_main.c"
APP07 = SST / "05_apps" / "app_07_PDF_Diagnozer_Analyser_Visualizer" / "app_07-v0.2.1"
ONEAPI_SETVARS = Path(r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat")
PYTHON313 = Path(r"C:\Program Files\Python313\python.exe")
REPORT_CONTRACT = A002 / "Outputs_Ruban" / "Ruban_R0154_v0.3.4_report_contract.json"
RR_BUILD = RR_SRC / "build-mingw"
GCC = Path(r"C:\msys64\mingw64\bin\gcc.exe")
VENDOR = PKG / "vendor"
CONTRACTS_DIR = OUT / "contracts"


def search_final_vects(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(p for p in root.rglob("*.final.vect") if p.is_file())


def _recorded_vect(result_json: Path) -> Path | None:
    if not result_json.is_file():
        return None
    doc = json.loads(result_json.read_text(encoding="utf-8"))
    raw = (doc.get("rr") or {}).get("final_vect")
    if not raw:
        return None
    return Path(raw)


def resolve_checkpoint_vect(result_json: Path, search_root: Path) -> Path:
    recorded = _recorded_vect(result_json)
    if recorded is not None and recorded.is_file():
        return recorded
    found = search_final_vects(search_root)
    if recorded is not None:
        named = [p for p in found if p.name == recorded.name]
        if named:
            return named[-1]
    if not found:
        raise FileNotFoundError(f"no final.vect under {search_root} (recorded={recorded})")
    return found[-1]


def resolve_e03_vect() -> Path:
    return resolve_checkpoint_vect(E03_PILOT_RESULT, E03_SEARCH)


def resolve_e04_vect() -> Path:
    return resolve_checkpoint_vect(E04_SMOKE_RESULT, E04_SEARCH)


def sibling_struts(vect: Path) -> Path | None:
    candidate = vect.with_suffix(".struts")
    if candidate.is_file():
        return candidate
    alt = vect.parent / (vect.name.replace(".final.vect", ".final.struts"))
    return alt if alt.is_file() else None


def assert_readonly_parents(*paths: Path) -> None:
    banned = {V030.resolve(), V031.resolve(), V032.resolve(), V033.resolve()}
    for path in paths:
        resolved = path.resolve()
        for root in banned:
            if resolved == root or root in resolved.parents:
                raise RuntimeError(f"refusing to write inside frozen outputs: {resolved}")
