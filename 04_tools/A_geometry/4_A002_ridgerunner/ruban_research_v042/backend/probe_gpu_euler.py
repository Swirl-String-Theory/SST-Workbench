"""H08 / H15 probes: GPU device + finite-core Euler backend availability."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from ruban_research_v042.hashutil import dump_json
from ruban_research_v042.paths import ETG, OUTPUTS, SST, ensure_out_dirs


def probe_gpu() -> dict[str, Any]:
    ensure_out_dirs()
    sycl = shutil.which("sycl-ls")
    out: dict[str, Any] = {
        "experiment_id": "H08",
        "sycl_ls_path": sycl,
        "devices": [],
        "gpu_science_pass": False,
        "note": "Device detection is not GPU-science PASS.",
    }
    if sycl:
        try:
            p = subprocess.run([sycl], capture_output=True, text=True, timeout=60)
            out["sycl_ls_exit"] = p.returncode
            out["sycl_ls_stdout"] = p.stdout[-5000:]
            out["sycl_ls_stderr"] = p.stderr[-2000:]
        except Exception as exc:
            out["sycl_ls_error"] = str(exc)
    else:
        out["sycl_ls_error"] = "sycl-ls not on PATH"
    # Check for existing DD32 native artifacts under A002 v034
    dd32 = SST / "04_tools" / "A_geometry" / "4_A002_ridgerunner" / "ruban_research_v034"
    out["v034_gpu_parity_present"] = (dd32 / "gpu_parity.py").is_file() if dd32.is_dir() else False
    out["execution_state"] = "PROBED"
    out["scientific_status"] = "BLOCKED" if not out.get("sycl_ls_path") else "UNRESOLVED"
    out["blocker"] = (
        None
        if out.get("sycl_ls_path")
        else "No sycl-ls on PATH; Arc A770 parity not executed this session"
    )
    dump_json(OUTPUTS / "backend" / "gpu_device_manifest.json", out)
    dump_json(
        OUTPUTS / "backend" / "cpu_gpu_parity.json",
        {
            "status": "BLOCKED",
            "reason": "GPU kernel parity not executed; reference CPU results remain valid",
            "does_not_block_H5": True,
        },
    )
    return out


def probe_euler() -> dict[str, Any]:
    ensure_out_dirs()
    a076 = SST / "01_research" / "A_falsifiers" / "A076_finite_core_euler"
    # A076 may not exist; probe known families
    candidates = {
        "A076": list((SST / "01_research" / "A_falsifiers").glob("A076*")),
        "A080": list((SST / "01_research" / "A_falsifiers").glob("A080*")),
        "A075": list((SST / "01_research" / "A_falsifiers").glob("A075*")),
        "ETG": [ETG] if ETG.is_dir() else [],
    }
    etg_readme = ETG / "README_NL.md" if ETG.is_dir() else None
    equations_note = (
        "ETG 0.4.1 provides trajectory/field initialisation adapters and FP32/complex64 "
        "periodic FFT Euler pathways in related falsifiers; not certified unbounded-domain "
        "finite-core free-space Euler equivalent to Rosenhead filament dynamics."
    )
    report = {
        "experiment_id": "H15",
        "candidates_found": {k: [str(p) for p in v] for k, v in candidates.items()},
        "etg_present": ETG.is_dir(),
        "equations_probe": equations_note,
        "scientific_status": "BLOCKED",
        "execution_state": "PROBED_NOT_EXECUTED",
        "blocker": (
            "No independently validated unbounded-domain finite-core incompressible Euler "
            "backend certified for Rosenhead-equivalent filament comparison was executed. "
            "ETG/A080/A075 pathways are periodic/FFT and/or provider-specific; H8 remains BLOCKED."
        ),
        "ring_controls_independent_of_trefoil_RE": True,
    }
    dump_json(OUTPUTS / "euler" / "euler_backend_validation.json", report)
    dump_json(
        OUTPUTS / "euler" / "filament_euler_comparison.json",
        {"status": "BLOCKED", "reason": report["blocker"]},
    )
    return report


def run() -> dict[str, Any]:
    """Conditional G/H: Framework DD32 / A080 pilot — BLOCKED if not certified Rosenhead."""
    g = probe_gpu()
    e = probe_euler()
    # Explicit: do not claim Electron Closure / fake Euler / GPU-from-availability
    out = {
        "gpu": g,
        "euler": e,
        "DD32_not_IEEE_FP64": True,
        "A080_periodic_not_free_space_H_EULER": True,
        "scientific_claims_forbidden": [
            "Electron_Closure",
            "fake_Euler_equivalence",
            "GPU_PASS_from_device_availability_alone",
        ],
    }
    dump_json(OUTPUTS / "backend" / "gh_conditional_summary.json", out)
    return out


def main() -> None:
    out = run()
    print("GPU", out["gpu"]["scientific_status"], out["gpu"].get("blocker"))
    print("EULER", out["euler"]["scientific_status"])


if __name__ == "__main__":
    main()
