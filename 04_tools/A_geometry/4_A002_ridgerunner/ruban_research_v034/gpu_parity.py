"""Arc A770 GPU parity via Framework v1.1.2 DD32 (FP32x2) SYCL Biot-Savart worker.

This replaces the ad-hoc FP32 kernel. Precision policy follows
SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV:
  - DD32 is screening only (not IEEE FP64)
  - parity vs Python FP64 midpoint Biot-Savart reference
  - FP32 improvement gate (>=20x) as in backend_selftest
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np

from ruban_cert_v020.geometry import parse_vect_points, total_length

from .constants import (
    EXEC_EXECUTED,
    EXEC_FAILED,
    EXEC_NOT_EXECUTED,
    GATE_BLOCKED,
    GATE_FAIL,
    GATE_PASS,
    HYDRO_PRIMARY_DELTA_RATIO,
)
from .paths import OUT, T05_FULL_VECT
from .records import jdump, sha256_file

FRAMEWORK_ROOT = Path(
    r"C:\workspace\projects\SST-Workbench\06_templates\SST_Falsifier_Framework"
    r"\SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV"
)
DD32_INSTANCE = Path(__file__).resolve().parent / "native" / "dd32_instance"

# Framework backend_selftest defaults.
DD32_TOL = 1.0e-8
DD32_MIN_IMPROVEMENT = 20.0
FP32_TOL = 5.0e-4  # informational screening only


def _import_framework():
    root = str(FRAMEWORK_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)
    from sst_falsifier import sycl_worker  # type: ignore
    from sst_falsifier.backends import python_ref  # type: ignore

    return sycl_worker, python_ref


def _rel_l2(a: np.ndarray, b: np.ndarray) -> float:
    diff = np.asarray(a, dtype=np.float64) - np.asarray(b, dtype=np.float64)
    bn = float(np.linalg.norm(b))
    return float(np.linalg.norm(diff) / bn) if bn > 1e-30 else float(np.linalg.norm(diff))


def run_gpu_parity(pts: np.ndarray | None = None) -> dict[str, Any]:
    if not FRAMEWORK_ROOT.is_dir():
        return {
            "execution_state": EXEC_NOT_EXECUTED,
            "scientific_status": GATE_BLOCKED,
            "reason": f"Framework v1.1.2 missing: {FRAMEWORK_ROOT}",
            "pass_on_sycl_ls": False,
        }
    src = DD32_INSTANCE / "native" / "cpp" / "sycl_worker.cpp"
    if not src.is_file():
        return {
            "execution_state": EXEC_NOT_EXECUTED,
            "scientific_status": GATE_BLOCKED,
            "reason": f"DD32 SYCL worker source missing: {src}",
            "pass_on_sycl_ls": False,
        }

    if pts is None:
        pts = parse_vect_points(T05_FULL_VECT)
    pts = np.asarray(pts, dtype=np.float64)
    # Midpoint regularized Biot-Savart (framework kernel), queries = vertices.
    queries = pts.copy()
    core = float(HYDRO_PRIMARY_DELTA_RATIO * total_length(pts))
    gamma = 1.0

    try:
        sycl_worker, python_ref = _import_framework()
    except Exception as exc:
        return {
            "execution_state": EXEC_NOT_EXECUTED,
            "scientific_status": GATE_BLOCKED,
            "reason": f"failed to import framework v1.1.2: {type(exc).__name__}: {exc}",
            "pass_on_sycl_ls": False,
        }

    # Explicit FP32 screening allowed only for the improvement ratio.
    os.environ["SST_SYCL_ALLOW_FP32"] = "1"

    probe = sycl_worker.probe_worker(DD32_INSTANCE, force_build=True)
    if not probe.get("available"):
        return {
            "execution_state": EXEC_FAILED,
            "scientific_status": GATE_FAIL,
            "reason": "Framework SYCL worker unavailable / build failed",
            "probe": probe,
            "pass_on_sycl_ls": False,
            "framework": str(FRAMEWORK_ROOT),
        }

    device = str(probe.get("device_name") or "")
    used_a770 = "A770" in device
    ref = python_ref.biot_savart(pts, queries, gamma=gamma, core=core)

    try:
        dd, dd_res = sycl_worker.biot_savart(
            DD32_INSTANCE, pts, queries, gamma=gamma, core=core, precision="dd32"
        )
        fp, fp_res = sycl_worker.biot_savart(
            DD32_INSTANCE, pts, queries, gamma=gamma, core=core, precision="fp32"
        )
    except Exception as exc:
        sycl_worker.shutdown_worker(DD32_INSTANCE)
        return {
            "execution_state": EXEC_FAILED,
            "scientific_status": GATE_FAIL,
            "reason": f"DD32/FP32 SYCL launch failed: {type(exc).__name__}: {exc}",
            "probe": {k: v for k, v in probe.items() if k != "build"},
            "build": probe.get("build"),
            "pass_on_sycl_ls": False,
            "used_arc_a770": used_a770,
            "device_name": device,
        }

    rel_dd = _rel_l2(dd, ref)
    rel_fp = _rel_l2(fp, ref)
    improvement = float(rel_fp / max(rel_dd, 1e-30))
    dd_pass = bool(rel_dd <= DD32_TOL)
    improve_pass = bool(improvement >= DD32_MIN_IMPROVEMENT)
    passed = bool(dd_pass and improve_pass and used_a770)

    exe = DD32_INSTANCE / "build" / "sst_sycl_worker.exe"
    doc = {
        "execution_state": EXEC_EXECUTED,
        "scientific_status": GATE_PASS if passed else GATE_FAIL,
        "reason": None
        if passed
        else (
            "Arc A770 not selected"
            if not used_a770
            else (
                f"DD32 rel-L2={rel_dd} exceeds {DD32_TOL}"
                if not dd_pass
                else f"DD32 improvement vs FP32={improvement} < {DD32_MIN_IMPROVEMENT}"
            )
        ),
        "pass_on_sycl_ls": False,
        "framework_root": str(FRAMEWORK_ROOT),
        "framework_version": "1.1.2_RC2_GPU_AUTOENV",
        "precision": "dd32-fp32x2",
        "ieee_fp64": False,
        "authority": "SCREENING_ONLY",
        "note": (
            "Uses Framework v1.1.2 SYCL DD32 Biot-Savart worker (midpoint regularized kernel). "
            "DD32 is double-single / FP32x2, not IEEE FP64. Scientific certification remains "
            "Python/C++ FP64 unless a future campaign preregisters stronger DD32 authority."
        ),
        "device_name": device,
        "used_arc_a770": used_a770,
        "is_gpu": bool(probe.get("is_gpu")),
        "native_fp64_on_device": bool(probe.get("fp64")),
        "N": int(len(pts)),
        "n_queries": int(len(queries)),
        "gamma": gamma,
        "core": core,
        "kernel": "framework midpoint regularized Biot-Savart",
        "rel_err_dd32_vs_python_fp64": rel_dd,
        "rel_err_fp32_vs_python_fp64": rel_fp,
        "dd32_improvement_vs_fp32": improvement,
        "threshold_dd32_rel": DD32_TOL,
        "threshold_min_improvement": DD32_MIN_IMPROVEMENT,
        "threshold_fp32_rel_info": FP32_TOL,
        "dd32_backend_result": dd_res.to_dict() if hasattr(dd_res, "to_dict") else str(dd_res),
        "fp32_backend_result": fp_res.to_dict() if hasattr(fp_res, "to_dict") else str(fp_res),
        "worker_source_sha256": sha256_file(src),
        "worker_exe_sha256": sha256_file(exe) if exe.is_file() else None,
        "build": probe.get("build"),
        "probe_protocol_version": probe.get("protocol_version"),
        "dd32_nominal_significand_bits": probe.get("dd32_nominal_significand_bits", 48),
    }
    sycl_worker.shutdown_worker(DD32_INSTANCE)
    return doc


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    doc = run_gpu_parity()
    jdump(OUT / "hydrodynamics" / "gpu_parity.json", doc)
    print(
        f"gpu DD32 state={doc.get('execution_state')} status={doc.get('scientific_status')} "
        f"rel={doc.get('rel_err_dd32_vs_python_fp64')} "
        f"improve={doc.get('dd32_improvement_vs_fp32')} a770={doc.get('used_arc_a770')}",
        flush=True,
    )
    return 0 if doc.get("execution_state") == EXEC_EXECUTED else 1


if __name__ == "__main__":
    raise SystemExit(main())
