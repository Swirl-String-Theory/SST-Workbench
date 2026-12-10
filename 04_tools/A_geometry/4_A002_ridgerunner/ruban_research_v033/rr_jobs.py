"""Ridgerunner launches. The production executable path is never replaced."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ruban_cert_v020.rr_runner import configure_env, run_ridgerunner

from .constants import A_TARGET, BUDGET_SMOKE_MIN, BUDGET_SMOKE_STEPS
from .paths import RR_EXE


def prepare_runtime() -> Path:
    """Put MinGW and the ridge-prefix DLLs on PATH. Returns the production executable."""
    exe = configure_env(8)
    if exe.resolve() != RR_EXE.resolve() and not RR_EXE.is_file():
        raise RuntimeError(f"production ridgerunner missing: {RR_EXE}")
    return RR_EXE if RR_EXE.is_file() else exe


def smoke(exe: Path, pts: np.ndarray, work: Path, tag: str, extra: list[str]) -> dict:
    if exe.resolve() == RR_EXE.resolve():
        role = "production"
    else:
        role = "patched"
        if "ridge-prefix" in str(exe.resolve()).lower() and exe.name.startswith("ridgerunner"):
            raise RuntimeError("refusing to treat a ridge-prefix binary as the patched executable")
    args = ["--EqOn", "-s", str(BUDGET_SMOKE_STEPS), f"--StopTime={int(BUDGET_SMOKE_MIN)}", *extra]
    if any(flag.lower().startswith("--timewarp") for flag in args):
        raise RuntimeError("Timewarp stays off")
    work.mkdir(parents=True, exist_ok=True)
    with (work / "commands.txt").open("a", encoding="utf-8") as handle:
        result = run_ridgerunner(
            pts, workdir=work, tag=tag, exe=exe, args=args, tube_radius=A_TARGET, threads=8,
            autoscale=False, log_fh=handle,
        )
    result["binary_role"] = role
    result["binary"] = str(exe)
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
