"""Ridgerunner invocation helpers (installed CLI only; no invented flags)."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np

from .constants import A_RR
from .geometry import (
    edge_stats,
    parse_vect_points,
    points_to_vect_text,
    rop_d,
    rop_rad,
    write_xyz,
)

BUNDLE = Path(__file__).resolve().parents[1]
PROJECTS = BUNDLE.parents[3]


def configure_env(threads: int = 8) -> Path:
    prefix = Path(os.environ.get("RIDGERUNNER_PREFIX", str(PROJECTS / "ridge-prefix")))
    mingw = Path(os.environ.get("MINGW64_BIN", r"C:\msys64\mingw64\bin"))
    exe = Path(
        os.environ.get(
            "RIDGERUNNER_EXE",
            str(prefix / "bin" / "ridgerunner_multithread.exe"),
        )
    )
    if not exe.is_file():
        exe = prefix / "bin" / "ridgerunner.exe"
    if not exe.is_file():
        raise FileNotFoundError(f"ridgerunner not found under {prefix}")
    os.environ["RIDGERUNNER_EXE"] = str(exe)
    os.environ["PATH"] = (
        str(prefix / "bin")
        + os.pathsep
        + str(mingw)
        + os.pathsep
        + os.environ.get("PATH", "")
    )
    os.environ["OMP_NUM_THREADS"] = str(threads)
    return exe


def environment_report(exe: Path) -> dict[str, Any]:
    help_text = subprocess.check_output([str(exe), "--help"], text=True, stderr=subprocess.STDOUT)
    # Version banner appears when argv missing; capture separately
    try:
        ver = subprocess.check_output([str(exe)], text=True, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as exc:
        ver = exc.output or ""
    return {
        "executable": str(exe),
        "help_text_path_hint": "logs/ridgerunner_help.txt",
        "version_banner": "\n".join(ver.splitlines()[:8]),
        "has_flag_autoscale_a": "-a" in help_text or "--Autoscale" in help_text,
        "has_flag_resolution_r": (
            ("-r" in help_text or "--res" in help_text)
            and "verts/rop" in help_text.lower()
        ),
        "has_flag_stop_residual": "--StopResidual" in help_text,
        "has_flag_eqon": "--EqOn" in help_text,
        "has_flag_lambda": "--Lambda" in help_text,
        "has_flag_symmetry": "--Symmetry" in help_text,
        "resolution_flag_note": (
            "Installed Ridgerunner 2.3.1 has -r/--res COMMENTED OUT in source; "
            "exact N600/N1200 meshes obtained by external arc-length resample + -c re-relax."
        ),
        "tube_radius_default": A_RR,
        "lambda_cli_meaning": "minimum radius of curvature for unit rope (gLambda)",
        "lambda_default_installed": 1.0,
        "threads_flag": "--Threads",
    }


def last_logfile_value(path: Path) -> float | None:
    if not path.is_file():
        return None
    last = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            try:
                last = float(parts[-1])
            except ValueError:
                continue
    return last


def _residual_converged(residual: float | None, args: list[str]) -> bool:
    if residual is None:
        return False
    for a in args:
        if a.startswith("--StopResidual="):
            try:
                return float(residual) <= float(a.split("=", 1)[1])
            except ValueError:
                return False
    return False


def parse_stop_reason(text: str) -> str | None:
    low = text.lower()
    if "residual" in low and "residualthreshold" in low.replace(" ", ""):
        return "residual"
    if "maximum number of steps" in low:
        return "max_steps"
    if "stop20" in low:
        return "stop20"
    if "stoptime" in low or "wall clock" in low:
        return "stop_time"
    return None


def run_ridgerunner(
    pts: np.ndarray,
    *,
    workdir: Path,
    tag: str,
    exe: Path,
    args: list[str],
    tube_radius: float = A_RR,
    threads: int = 8,
    autoscale: bool = False,
    log_fh=None,
) -> dict[str, Any]:
    """Run RR on a point array; returns metrics + polished points path."""
    workdir.mkdir(parents=True, exist_ok=True)
    stem = f"geom_{tag}"
    vect = workdir / f"{stem}.vect"
    vect.write_text(points_to_vect_text(pts, stem), encoding="utf-8")

    cmd = [str(exe)]
    if autoscale:
        cmd.append("-a")
    else:
        cmd.append("-c")
    cmd += [
        f"--TubeRadius={tube_radius}",
        f"--Threads={threads}",
        "--Rcond",
        "--NoPNGOutput",
        "--MaxVectDirSize=100M",
        *args,
        vect.name,
    ]
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(exe.parent), env.get("PATH", "")])
    if log_fh:
        log_fh.write("CMD: " + " ".join(cmd) + "\n")
        log_fh.flush()

    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=str(workdir),
        env=env,
        capture_output=True,
        text=True,
    )
    elapsed = time.perf_counter() - t0
    stdout = (proc.stdout or "") + (proc.stderr or "")
    (workdir / f"{stem}.stdout.txt").write_text(stdout, encoding="utf-8")
    if log_fh:
        log_fh.write(f"DONE tag={tag} rc={proc.returncode} elapsed_s={elapsed:.2f}\n")
        log_fh.flush()

    rr_dir = workdir / f"{stem}.rr"
    final_vect = rr_dir / f"{stem}.final.vect"
    atstart = rr_dir / f"{stem}.atstart.vect"
    result: dict[str, Any] = {
        "tag": tag,
        "returncode": proc.returncode,
        "elapsed_s": elapsed,
        "cmd": cmd,
        "rr_dir": str(rr_dir),
        "final_vect": str(final_vect) if final_vect.is_file() else None,
        "atstart_vect": str(atstart) if atstart.is_file() else None,
        "final_struts": str(rr_dir / f"{stem}.final.struts"),
        "tube_radius": tube_radius,
        "autoscale": autoscale,
        "stop_reason": parse_stop_reason(stdout),
    }
    if final_vect.is_file():
        polished = parse_vect_points(final_vect)
        out_xyz = workdir / f"{stem}_polished.xyz"
        write_xyz(out_xyz, polished)
        st = edge_stats(polished)
        logfiles = rr_dir / "logfiles"
        length = last_logfile_value(logfiles / "length.dat") or st["length"]
        thickness = last_logfile_value(logfiles / "thickness.dat")
        ropelength = last_logfile_value(logfiles / "ropelength.dat")
        residual = last_logfile_value(logfiles / "residual.dat")
        rcond = last_logfile_value(logfiles / "rcond.dat")
        result.update(
            {
                "points_path": str(out_xyz),
                "n_vertices": int(len(polished)),
                "length": float(length),
                "thickness": thickness,
                "ropelength_rr": ropelength,
                "residual": residual,
                "rcond": rcond,
                "edge_stats": st,
                "rop_rad_from_L_over_a": rop_rad(float(length), tube_radius),
                "rop_D_from_L_over_D": rop_d(float(length), 2.0 * tube_radius),
                "rop_rad_from_L_over_Thi": (
                    float(length) / float(thickness)
                    if thickness and float(thickness) > 0
                    else None
                ),
                "residual_converged": _residual_converged(residual, args),
            }
        )
        if atstart.is_file():
            start_pts = parse_vect_points(atstart)
            result["normalized_start_n"] = int(len(start_pts))
            result["normalized_start_length"] = float(edge_stats(start_pts)["length"])
    else:
        result["error"] = "missing final.vect"
        result["stdout_tail"] = stdout[-4000:]
    (workdir / f"{stem}_metrics.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    return result
