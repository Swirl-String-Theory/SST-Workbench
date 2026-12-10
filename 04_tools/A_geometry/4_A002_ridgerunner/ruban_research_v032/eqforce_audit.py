"""EqForceOn audit: source locations plus original-objective residual on E03."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .paths import RIDGE_SRC

SITES = (
    {"file": "ridgerunner_main.c", "function": "main", "line": 133, "role": "--EqForceOn declaration"},
    {"file": "ridgerunner_main.c", "function": "main", "line": 322, "role": "--EqMultiplier is assigned"},
    {"file": "ridgerunner_main.c", "function": "main", "line": 324, "role": "--EqForceOn forces eqMult=1, otherwise eqMult=0 and wipes EqMultiplier"},
    {"file": "ridgerunner_main.c", "function": "main", "line": 431, "role": "state.eqMultiplier receives eqMult"},
    {"file": "ridgerunner_main.c", "function": "initializeState", "line": 1041, "role": "default eqMultiplier=1 before the CLI overwrite"},
    {"file": "stepper.c", "function": "inputForce", "line": 1936, "role": "dlenForce writes the original length gradient"},
    {"file": "stepper.c", "function": "inputForce", "line": 1938, "role": "eqForce is added to that same buffer"},
    {"file": "stepper.c", "function": "stepDirection", "line": 1957, "role": "inputForce is built, then resolveForce projects it"},
    {"file": "stepper.c", "function": "eqForce", "line": 3977, "role": "tangential equilateralization force"},
    {"file": "stepper.c", "function": "resolveForce", "line": 4125, "role": "projects the combined force onto the constraints"},
    {"file": "stepper.c", "function": "resolveForce", "line": 4347, "role": "logged residual is the combined-force residual"},
)


def read_sites(root: Path | None = None) -> list[dict[str, Any]]:
    base = Path(root) if root is not None else RIDGE_SRC
    rows = []
    for site in SITES:
        path = base / site["file"]
        text = ""
        if path.is_file():
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            idx = int(site["line"]) - 1
            if 0 <= idx < len(lines):
                text = lines[idx].strip()
        rows.append({**site, "source": text, "path": str(path), "found": bool(text)})
    return rows


def certification_uses_original(eq_force_on: bool, chi_original: float | None, native_residual: float | None) -> dict[str, Any]:
    return {
        "eq_force_on": eq_force_on,
        "objective_for_certification": "original_length",
        "native_residual_counts_for_certification": False if eq_force_on else True,
        "chi_original": chi_original,
        "native_residual": native_residual,
        "native_is_combined_force_when_EqForceOn": True,
        "reason": (
            "With --EqForceOn, resolveForce projects dlenForce+eqForce. "
            "The logfile residual is that combined residual. "
            "Certification uses only the original length-gradient chi."
        ),
    }
