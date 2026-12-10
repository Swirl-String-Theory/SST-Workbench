"""Ridgerunner launches with fail-closed experiment contracts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ruban_cert_v020.rr_runner import configure_env, run_ridgerunner

from .constants import A_TARGET, BUDGET_SMOKE_MIN, BUDGET_SMOKE_STEPS
from .contracts import ContractViolation, assert_launch_matches_contract
from .paths import RR_EXE
from .records import sha256_points


def prepare_runtime() -> Path:
    """Put MinGW and the ridge-prefix DLLs on PATH. Returns the production executable."""
    exe = configure_env(8)
    if exe.resolve() != RR_EXE.resolve() and not RR_EXE.is_file():
        raise RuntimeError(f"production ridgerunner missing: {RR_EXE}")
    return RR_EXE if RR_EXE.is_file() else exe


def _role(exe: Path) -> str:
    if exe.resolve() == RR_EXE.resolve():
        return "production"
    if "ridge-prefix" in str(exe.resolve()).lower() and exe.name.startswith("ridgerunner"):
        raise RuntimeError("refusing to treat a ridge-prefix binary as the patched executable")
    return "patched"


def smoke(
    exe: Path,
    pts: np.ndarray,
    work: Path,
    tag: str,
    extra: list[str],
    *,
    contract: dict[str, Any] | None = None,
    steps: int = BUDGET_SMOKE_STEPS,
    stop_min: int = BUDGET_SMOKE_MIN,
) -> dict:
    role = _role(exe)
    args = ["--EqOn", "-s", str(steps), f"--StopTime={int(stop_min)}", *extra]
    if any(flag.lower().startswith("--timewarp") for flag in args):
        raise RuntimeError("Timewarp stays off")
    parent_sha = sha256_points(np.asarray(pts, dtype=np.float64))
    if contract is not None:
        assert_launch_matches_contract(
            contract,
            executable=exe,
            argv=args,
            parent_sha256=parent_sha if contract.get("parent_geometry_sha256") else None,
        )
    work.mkdir(parents=True, exist_ok=True)
    with (work / "commands.txt").open("a", encoding="utf-8") as handle:
        result = run_ridgerunner(
            pts,
            workdir=work,
            tag=tag,
            exe=exe,
            args=args,
            tube_radius=A_TARGET,
            threads=8,
            autoscale=False,
            log_fh=handle,
        )
    result["binary_role"] = role
    result["binary"] = str(exe)
    result["contract_id"] = None if contract is None else contract.get("id")
    result["parent_geometry_sha256"] = parent_sha
    text = ""
    stdout = work / f"geom_{tag}.stdout.txt"
    if stdout.is_file():
        text = stdout.read_text(encoding="utf-8", errors="replace")
    coeff = None
    for line in text.splitlines():
        if line.startswith("SST_EQMULT_V033 coefficient="):
            coeff = float(line.split("=", 1)[1].split()[0])
    result["logged_eq_coefficient"] = coeff
    result["stdout_tail"] = text[-1500:]
    return result


def require_contract_or_die(contract: dict[str, Any] | None, experiment_id: str) -> dict[str, Any]:
    if contract is None:
        raise ContractViolation(f"{experiment_id}: missing frozen contract")
    return contract
