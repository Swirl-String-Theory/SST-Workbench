"""Refresh hydro summary + gate evidence after DD32 GPU run."""

from __future__ import annotations

from pathlib import Path

from ruban_research_v034.constants import EXEC_NOT_EXECUTED, GATE_BLOCKED
from ruban_research_v034.records import jdump, jload, make_gate

OUT = Path(__file__).resolve().parents[1] / "Outputs_Ruban" / "Ruban_R0154_Ridgerunner_Research_v0.3.4"


def main() -> int:
    gpu = jload(OUT / "hydrodynamics" / "gpu_parity.json")
    summary = jload(OUT / "hydrodynamics" / "summary.json")
    gates = []
    for g in summary.get("gates") or []:
        if g.get("id") == "G_HYDRO_GPU":
            gates.append(
                make_gate(
                    gate_id="G_HYDRO_GPU",
                    description="Framework v1.1.2 DD32 SYCL parity on Intel Arc A770",
                    scientific_status=gpu.get("scientific_status", GATE_BLOCKED),
                    execution_state=gpu.get("execution_state", EXEC_NOT_EXECUTED),
                    measured={
                        "rel_err_dd32_vs_python_fp64": gpu.get("rel_err_dd32_vs_python_fp64"),
                        "dd32_improvement_vs_fp32": gpu.get("dd32_improvement_vs_fp32"),
                        "used_arc_a770": gpu.get("used_arc_a770"),
                        "device_name": gpu.get("device_name"),
                        "precision": gpu.get("precision"),
                    },
                    threshold={
                        "dd32_rel": gpu.get("threshold_dd32_rel"),
                        "min_improvement": gpu.get("threshold_min_improvement"),
                    },
                    reason=gpu.get("reason") or gpu.get("note"),
                )
            )
        else:
            gates.append(g)
    summary["gates"] = gates
    summary["gpu_parity"] = {
        "execution_state": gpu.get("execution_state"),
        "scientific_status": gpu.get("scientific_status"),
        "precision": gpu.get("precision"),
        "framework_version": gpu.get("framework_version"),
        "rel_err_dd32_vs_python_fp64": gpu.get("rel_err_dd32_vs_python_fp64"),
        "dd32_improvement_vs_fp32": gpu.get("dd32_improvement_vs_fp32"),
        "used_arc_a770": gpu.get("used_arc_a770"),
    }
    jdump(OUT / "hydrodynamics" / "summary.json", summary)
    print(
        "updated",
        gpu.get("scientific_status"),
        gpu.get("rel_err_dd32_vs_python_fp64"),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
