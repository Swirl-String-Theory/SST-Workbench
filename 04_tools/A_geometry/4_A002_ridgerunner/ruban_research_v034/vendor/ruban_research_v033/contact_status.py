"""Contact-file states. An absent file is not an empty contact set."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ruban_research_v030.struts import parse_struts_file_fractional

from .constants import (
    CONTACT_COMPLETENESS_UNRESOLVED,
    CONTACT_DETECTED,
    CONTACT_FILE_MISSING,
    CONTACT_INVALID,
    CONTACT_VALID_EMPTY,
    OBJECTIVE_ORIGINAL,
    TOL_CONTACT_ACTIVATION_REL,
)


def classify_contact_file(path: Path | str | None) -> dict[str, Any]:
    if path is None or not Path(path).is_file():
        return {
            "contact_status": CONTACT_FILE_MISSING,
            "parse_ok": False,
            "n_struts": 0,
            "n_kinks": 0,
            "data": None,
            "path": None if path is None else str(path),
        }
    file_path = Path(path)
    text = file_path.read_text(encoding="utf-8", errors="replace")
    if "STRUTS" not in text.upper():
        return {
            "contact_status": CONTACT_INVALID,
            "parse_ok": False,
            "n_struts": 0,
            "n_kinks": 0,
            "data": None,
            "path": str(file_path),
            "reason": "STRUTS header missing",
        }
    data = parse_struts_file_fractional(file_path)
    header_n = int(data.get("n_struts") or 0)
    header_k = int(data.get("n_kinks") or 0)
    parsed_n = len(data.get("struts") or [])
    parsed_k = len(data.get("kinks") or [])
    if header_n != parsed_n or header_k != parsed_k:
        return {
            "contact_status": CONTACT_INVALID,
            "parse_ok": False,
            "n_struts": parsed_n,
            "n_kinks": parsed_k,
            "data": data,
            "path": str(file_path),
            "reason": "header counts do not match parsed rows",
        }
    status = CONTACT_VALID_EMPTY if header_n == 0 and header_k == 0 else CONTACT_DETECTED
    return {
        "contact_status": status,
        "parse_ok": True,
        "n_struts": header_n,
        "n_kinks": header_k,
        "data": data,
        "path": str(file_path),
    }


def kkt_pass_allowed(contact_status: str, *, objective: str) -> bool:
    return contact_status == CONTACT_DETECTED and objective == OBJECTIVE_ORIGINAL


def resolve_contact_status(
    file_report: dict[str, Any],
    *,
    independent_min_distance: float | None,
    independent_search_complete: bool,
    sets_complete: bool | None,
    active_distance_cutoff: float | None = None,
) -> dict[str, Any]:
    """Min-distance agreement does not upgrade an incomplete contact set."""
    out = dict(file_report)
    out["independent_min_distance"] = independent_min_distance
    out["sets_complete"] = sets_complete
    status = file_report["contact_status"]
    if sets_complete is False:
        out["contact_status"] = CONTACT_COMPLETENESS_UNRESOLVED
        out["completeness_reason"] = "contact-set match is incomplete; min-distance agreement is not a substitute"
        return out
    if not independent_search_complete and status == CONTACT_DETECTED:
        out["contact_status"] = CONTACT_COMPLETENESS_UNRESOLVED
        out["completeness_reason"] = "independent self-distance search did not finish"
        return out
    if (
        status == CONTACT_VALID_EMPTY
        and independent_min_distance is not None
        and (active_distance_cutoff is None or independent_min_distance <= active_distance_cutoff)
    ):
        out["contact_status"] = CONTACT_COMPLETENESS_UNRESOLVED
        out["completeness_reason"] = "file is empty but the independent search found a critical pair"
        return out
    data = file_report.get("data") or {}
    lengths = [float(s["length"]) for s in (data.get("struts") or []) if s.get("length") is not None]
    if status == CONTACT_DETECTED and lengths and independent_min_distance is not None:
        file_min = min(lengths)
        if independent_min_distance + TOL_CONTACT_ACTIVATION_REL < file_min - 1e-4:
            if file_min - independent_min_distance > 1e-3:
                out["contact_status"] = CONTACT_COMPLETENESS_UNRESOLVED
                out["completeness_reason"] = "independent DCSD is shorter than every filed strut"
    return out
