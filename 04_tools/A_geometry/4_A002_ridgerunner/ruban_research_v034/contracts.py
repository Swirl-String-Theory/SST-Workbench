"""Programmatic experiment contracts. Fail closed on argv/exe mismatch."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .constants import MODE_CHECKPOINT
from .records import jdump, jload, sha256_file, sha256_points


class ContractViolation(RuntimeError):
    """Raised when a launch disagrees with its frozen contract."""


def sha256_points_file(path: Path) -> str:
    from ruban_cert_v020.geometry import parse_vect_points

    return sha256_points(parse_vect_points(path))


def make_contract(
    *,
    experiment_id: str,
    parent_vect: Path | None,
    parent_sha256: str | None,
    contact_sha256: str | None,
    executable: Path,
    argv: list[str],
    budgets: dict[str, Any],
    stop_rules: dict[str, Any],
    expected_mode: str = MODE_CHECKPOINT,
    notes: str | None = None,
) -> dict[str, Any]:
    exe = Path(executable)
    return {
        "id": experiment_id,
        "parent_geometry_path": None if parent_vect is None else str(parent_vect),
        "parent_geometry_sha256": parent_sha256,
        "parent_contact_sha256": contact_sha256,
        "executable_path": str(exe),
        "executable_sha256": sha256_file(exe),
        "argv": list(argv),
        "budgets": budgets,
        "stop_rules": stop_rules,
        "expected_mode": expected_mode,
        "notes": notes,
    }


def freeze_contract(path: Path, contract: dict[str, Any]) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    jdump(path, contract)
    return contract


def load_contract(path: Path) -> dict[str, Any]:
    doc = jload(path)
    if not isinstance(doc, dict) or "id" not in doc:
        raise ContractViolation(f"invalid contract at {path}")
    return doc


def _normalize_argv(argv: list[str]) -> list[str]:
    return [str(a) for a in argv]


def assert_launch_matches_contract(
    contract: dict[str, Any],
    *,
    executable: Path,
    argv: list[str],
    parent_sha256: str | None = None,
) -> None:
    """Fail closed before spawning ridgerunner."""
    exe = Path(executable).resolve()
    expected_exe = Path(contract["executable_path"]).resolve()
    if exe != expected_exe:
        raise ContractViolation(
            f"{contract['id']}: executable path mismatch: got {exe}, expected {expected_exe}"
        )
    got_hash = sha256_file(exe)
    want_hash = contract.get("executable_sha256")
    if want_hash and got_hash != want_hash:
        raise ContractViolation(
            f"{contract['id']}: executable sha256 mismatch: got {got_hash}, expected {want_hash}"
        )
    got_argv = _normalize_argv(argv)
    want_argv = _normalize_argv(list(contract.get("argv") or []))
    if got_argv != want_argv:
        raise ContractViolation(
            f"{contract['id']}: argv mismatch:\n  got={got_argv}\n  expected={want_argv}"
        )
    if parent_sha256 is not None and contract.get("parent_geometry_sha256"):
        if parent_sha256 != contract["parent_geometry_sha256"]:
            raise ContractViolation(
                f"{contract['id']}: parent geometry sha256 mismatch: "
                f"got {parent_sha256}, expected {contract['parent_geometry_sha256']}"
            )


def label_inherited_config_differs(row: dict[str, Any], reason: str) -> dict[str, Any]:
    out = dict(row)
    out["execution_state"] = "EXECUTED_CONFIGURATION_DIFFERS_FROM_REGISTERED_PROTOCOL"
    out["config_differs_reason"] = reason
    out["immutable_inherited"] = True
    return out


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
