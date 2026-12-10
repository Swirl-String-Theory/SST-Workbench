"""Protocol C uses full thickness. Finite ratios are measurements, not PASS."""

from __future__ import annotations

from typing import Any

from .constants import A_TARGET, EXEC_EXECUTED, EXEC_NOT, GATE_FAIL, GATE_UNRESOLVED


def protocol_c_gate(thickness_report: dict[str, Any], ratio: float | None) -> dict[str, Any]:
    thi = thickness_report.get("Thi_full")
    status = thickness_report.get("completeness_status")
    used_minrad = bool(thickness_report.get("used_minrad_as_thickness"))
    if used_minrad or thi is None or status in (None, "UNRESOLVED", "MinRad_only"):
        return {
            "id": "H-HYDRO-THICKNESS",
            "scientific_status": GATE_UNRESOLVED,
            "execution_state": EXEC_NOT,
            "measured": None,
            "reason": "Protocol C is not executed from MinRad-only thickness",
        }
    return {
        "id": "H-HYDRO-THICKNESS",
        "scientific_status": GATE_UNRESOLVED,
        "execution_state": EXEC_EXECUTED,
        "measured": {"Thi_matched_to": A_TARGET, "R_hydro": ratio, "Thi_full": thi},
        "reason": "Ratio measured at a*=0.5 using full thickness. No Canon threshold promotes it to PASS.",
    }


def regularisation_gate(ratios: list[float] | None) -> dict[str, Any]:
    if not ratios:
        return {
            "id": "H-HYDRO-REGULARISATION",
            "scientific_status": GATE_UNRESOLVED,
            "execution_state": EXEC_NOT,
            "measured": None,
            "reason": "regularisation ladder was not run",
        }
    return {
        "id": "H-HYDRO-REGULARISATION",
        "scientific_status": GATE_UNRESOLVED,
        "execution_state": EXEC_EXECUTED,
        "measured": {"ratios": list(ratios), "n": len(ratios)},
        "reason": "Finite ratios are not a PASS. No convergence certificate is claimed.",
    }


def quadrature_gate(by_curve: dict[str, list[float]], *, required: tuple[str, ...]) -> dict[str, Any]:
    missing = [name for name in required if not by_curve.get(name)]
    if missing:
        return {
            "id": "H-HYDRO-QUADRATURE",
            "scientific_status": GATE_FAIL,
            "execution_state": EXEC_EXECUTED if by_curve else EXEC_NOT,
            "measured": {key: values for key, values in by_curve.items()},
            "reason": "quadrature ladder is missing " + ", ".join(missing),
        }
    return {
        "id": "H-HYDRO-QUADRATURE",
        "scientific_status": GATE_UNRESOLVED,
        "execution_state": EXEC_EXECUTED,
        "measured": {key: by_curve[key] for key in required},
        "reason": "Both curves were sampled. The ladder is a measurement, not a PASS.",
    }
