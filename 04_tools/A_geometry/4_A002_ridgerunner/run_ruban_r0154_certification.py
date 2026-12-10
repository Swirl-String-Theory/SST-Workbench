#!/usr/bin/env python3
"""Stage-1 Ruban T(2,3) B0=0.154 Ridgerunner certification pipeline.

Outputs under Outputs_Ruban/ruban_r0154_ridgerunner_run_YYYYMMDD/.
Does not claim electron-closure, mass derivation, or Euler stability.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from ruban_r0154_gates import (
    GILBERT_ROP_RAD_3_1,
    assign_status,
    edge_length_stats,
    evaluate_gates,
    ropelength,
)
from run_knotplot_txt import (
    build_metrics,
    components_to_txt,
    parse_vect_components,
    parse_xyz_txt,
    remove_duplicate_closure,
    run_ridgerunner_live,
    txt_to_vect_text,
)

BUNDLE = Path(__file__).resolve().parent
A001 = BUNDLE.parent / "4_A001_knotplot"
if str(A001) not in sys.path:
    sys.path.insert(0, str(A001))
from resample_closed_knot_txt import (  # noqa: E402
    resample_closed,
    write_xyz_txt,
)

Point = tuple[float, float, float]

DEFAULT_TUBE_RADIUS = 0.08
DEFAULT_THREADS = 8
GILBERT_NOTE = (
    "Rop_rad = L/a with a=tube_radius (octrope/Ridgerunner). "
    "Gilbert 3_1 reference Rop_rad ≈ 32.743; at D=1 (a=0.5) this is L≈16.37."
)


def log_line(run_log: Path, msg: str) -> None:
    stamp = datetime.now().isoformat(timespec="seconds")
    line = f"[{stamp}] {msg}"
    print(line, flush=True)
    with run_log.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_points_xyz(path: Path, points: list[Point]) -> None:
    write_xyz_txt(path, [points])


def load_points(path: Path) -> list[Point]:
    comps = remove_duplicate_closure(parse_xyz_txt(path))
    if len(comps) != 1:
        raise ValueError(f"{path}: expected 1 component, got {len(comps)}")
    return list(comps[0])


def length_of(points: list[Point]) -> float:
    return edge_length_stats(points)["length"]


def configure_rr_env(threads: int) -> Path:
    # BUNDLE = .../04_tools/A_geometry/4_A002_ridgerunner
    # parents[0]=A_geometry, [1]=04_tools, [2]=SST-Workbench, [3]=projects
    projects = BUNDLE.parents[3]
    prefix = Path(os.environ.get("RIDGERUNNER_PREFIX", str(projects / "ridge-prefix")))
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
        raise FileNotFoundError(f"ridgerunner executable not found under {prefix}")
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


def git_hash(repo: Path) -> str | None:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=str(repo),
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except (subprocess.CalledProcessError, FileNotFoundError, OSError):
        return None


def approximate_writhe(points: list[Point]) -> float:
    """Double-sum Gauss linking integral of the curve with itself (discretised)."""
    n = len(points)
    acc = 0.0
    for i in range(n):
        r1 = points[i]
        r1p = points[(i + 1) % n]
        dr1 = (r1p[0] - r1[0], r1p[1] - r1[1], r1p[2] - r1[2])
        m1 = ((r1[0] + r1p[0]) * 0.5, (r1[1] + r1p[1]) * 0.5, (r1[2] + r1p[2]) * 0.5)
        for j in range(i + 2, n if i > 0 else n - 1):
            if abs(i - j) % n <= 1:
                continue
            if i == 0 and j == n - 1:
                continue
            r2 = points[j]
            r2p = points[(j + 1) % n]
            dr2 = (r2p[0] - r2[0], r2p[1] - r2[1], r2p[2] - r2[2])
            m2 = ((r2[0] + r2p[0]) * 0.5, (r2[1] + r2p[1]) * 0.5, (r2[2] + r2p[2]) * 0.5)
            r = (m1[0] - m2[0], m1[1] - m2[1], m1[2] - m2[2])
            rn = math.sqrt(r[0] ** 2 + r[1] ** 2 + r[2] ** 2)
            if rn < 1e-15:
                continue
            cross = (
                dr1[1] * dr2[2] - dr1[2] * dr2[1],
                dr1[2] * dr2[0] - dr1[0] * dr2[2],
                dr1[0] * dr2[1] - dr1[1] * dr2[0],
            )
            triple = cross[0] * r[0] + cross[1] * r[1] + cross[2] * r[2]
            acc += triple / (rn ** 3)
    return acc / (2.0 * math.pi)


def write_topology_sidecar(path: Path, points: list[Point]) -> dict[str, Any]:
    writhe = approximate_writhe(points)
    data = {
        "component_count": 1,
        "n_vertices": len(points),
        "closed": True,
        "duplicate_endpoint": False,
        "construction": "analytic torus knot T(2,3) / trefoil 3_1 (E010/Ruban phase)",
        "knot_type_expected": "3_1",
        "approximate_writhe": writhe,
        "writhe_note": (
            "Discrete Gauss double integral; trefoil |Wr| is typically near 1, "
            "not a complete knot invariant."
        ),
        "linking_number_self": None,
        "safety_flags": {
            "is_unknot_excluded_by_construction": True,
            "multi_component": False,
        },
    }
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data


def perturb_points(
    points: list[Point],
    *,
    scale: float,
    seed: int,
) -> list[Point]:
    """Small random normal perturbation; recentre to preserve centroid."""
    rng = random.Random(seed)
    out: list[Point] = []
    for x, y, z in points:
        out.append(
            (
                x + scale * rng.uniform(-1.0, 1.0),
                y + scale * rng.uniform(-1.0, 1.0),
                z + scale * rng.uniform(-1.0, 1.0),
            )
        )
    cx = sum(p[0] for p in out) / len(out)
    cy = sum(p[1] for p in out) / len(out)
    cz = sum(p[2] for p in out) / len(out)
    ox = sum(p[0] for p in points) / len(points)
    oy = sum(p[1] for p in points) / len(points)
    oz = sum(p[2] for p in points) / len(points)
    dx, dy, dz = ox - cx, oy - cy, oz - cz
    return [(p[0] + dx, p[1] + dy, p[2] + dz) for p in out]


def parse_struts_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0, "raw_header": None}
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    struts: list[dict[str, Any]] = []
    kinks: list[dict[str, Any]] = []
    mode = None
    header = None
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        upper = line.upper()
        if upper.startswith("STRUTS"):
            mode = "struts"
            continue
        if upper.startswith("MINRAD") or upper.startswith("MRSTRUT") or upper.startswith("KINKS"):
            mode = "kinks"
            continue
        parts = line.split()
        if mode == "struts" and header is None and len(parts) >= 2:
            try:
                header = (int(float(parts[0])), int(float(parts[1])))
                continue
            except ValueError:
                pass
        if mode == "struts" and len(parts) >= 4:
            try:
                entry = {
                    "component_a": int(float(parts[0])),
                    "vertex_a": int(float(parts[1])),
                    "component_b": int(float(parts[2])),
                    "vertex_b": int(float(parts[3])),
                }
                if len(parts) >= 5:
                    entry["length"] = float(parts[4])
                if len(parts) >= 6:
                    entry["multiplier_lambda"] = float(parts[5])
                struts.append(entry)
            except ValueError:
                continue
        elif mode == "kinks" and len(parts) >= 2:
            try:
                entry = {
                    "component": int(float(parts[0])),
                    "vertex": int(float(parts[1])),
                }
                if len(parts) >= 3:
                    entry["multiplier_mu"] = float(parts[2])
                kinks.append(entry)
            except ValueError:
                continue
    return {
        "struts": struts,
        "kinks": kinks,
        "n_struts": len(struts),
        "n_kinks": len(kinks),
        "raw_header": header,
    }


def last_rcond(rr_dir: Path) -> float | None:
    path = rr_dir / "logfiles" / "rcond.dat"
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


def run_rr_on_txt(
    *,
    txt_path: Path,
    workdir: Path,
    tag: str,
    rr_args: list[str],
    tube_radius: float,
    threads: int,
    run_log: Path,
    exe: Path,
) -> dict[str, Any]:
    workdir.mkdir(parents=True, exist_ok=True)
    points = load_points(txt_path)
    vect_text = txt_to_vect_text([points], txt_path.name)

    out_stem = f"{txt_path.stem}_rr_{tag}"
    # Ridgerunner names .rr from the input basename; use out_stem for uniqueness.
    stage_vect = workdir / f"{out_stem}.vect"
    stage_vect.write_text(vect_text, encoding="utf-8")

    cmd = [
        str(exe),
        "-c",
        f"--TubeRadius={tube_radius}",
        f"--Threads={threads}",
        "--Rcond",
        "--NoPNGOutput",
        *rr_args,
        stage_vect.name,
    ]
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(exe.parent), env.get("PATH", "")])
    steps = _steps_from_args(rr_args)
    log_line(run_log, f"CMD[{tag}]: {' '.join(cmd)}")
    t0 = time.perf_counter()
    rc, stdout, elapsed = run_ridgerunner_live(
        cmd,
        cwd=workdir,
        env=env,
        total_steps=steps,
        verbose=False,
    )
    log_line(run_log, f"DONE[{tag}]: rc={rc} elapsed_s={elapsed:.2f}")

    rr_dir = workdir / f"{out_stem}.rr"
    final_vect = rr_dir / f"{out_stem}.final.vect"
    out_txt = workdir / f"{out_stem}.txt"
    metrics: dict[str, Any]
    if final_vect.is_file():
        comps = remove_duplicate_closure(parse_vect_components(final_vect))
        polished = list(comps[0])
        out_txt.write_text(components_to_txt([polished]), encoding="utf-8")
        metrics = build_metrics(
            source_txt=txt_path,
            checkpoint_tag=tag,
            steps=steps,
            rr_args=cmd[1:],
            out_components=[polished],
            rr_dir=rr_dir,
            final_vect=final_vect,
            out_txt=out_txt,
            stdout_text=stdout,
        )
        metrics["elapsed_s"] = elapsed
        metrics["returncode"] = rc
        metrics["tube_radius"] = tube_radius
        L = metrics.get("length")
        if L is None:
            L = length_of(polished)
            metrics["length"] = L
        # Prefer RR logfile ropelength (L/thickness) when present; else L/a.
        rr_rop = metrics.get("ropelength")
        thi = metrics.get("thickness")
        if rr_rop is not None and float(rr_rop) > 0:
            metrics["rop_rad"] = float(rr_rop)
        elif thi is not None and float(thi) > 0:
            metrics["rop_rad"] = float(L) / float(thi)
        else:
            metrics["rop_rad"] = ropelength(float(L), tube_radius)
        metrics["rop_rad_at_declared_tube"] = ropelength(float(L), tube_radius)
        metrics["thickness_convention"] = (
            "TubeRadius is radius a; D=2a; Rop_rad=L/a (= RR ropelength)"
        )
    else:
        metrics = {
            "source_txt": str(txt_path),
            "checkpoint_tag": tag,
            "returncode": rc,
            "elapsed_s": elapsed,
            "error": "missing final.vect",
            "stdout_tail": stdout[-2000:],
            "tube_radius": tube_radius,
        }
    metrics_path = workdir / f"{out_stem}.metrics.json"
    metrics_path.write_text(
        json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    metrics["metrics_path"] = str(metrics_path)
    metrics["out_txt"] = str(out_txt) if out_txt.is_file() else None
    metrics["rr_dir"] = str(rr_dir)
    metrics["final_struts"] = str(rr_dir / f"{out_stem}.final.struts")
    metrics["wall_clock_s"] = time.perf_counter() - t0
    return metrics


def _steps_from_args(rr_args: list[str]) -> int | None:
    for a in rr_args:
        if a.startswith("-s") and a != "-s":
            try:
                return int(a[2:])
            except ValueError:
                pass
        if a.startswith("--StopSteps="):
            try:
                return int(a.split("=", 1)[1])
            except ValueError:
                pass
    for i, a in enumerate(rr_args):
        if a in ("-s", "--StopSteps") and i + 1 < len(rr_args):
            try:
                return int(rr_args[i + 1])
            except ValueError:
                return None
    return None


def resample_copies(polish: list[Point], outdir: Path) -> dict[str, Path]:
    paths = {}
    for n in (300, 600, 1200):
        rs = resample_closed(polish, n)
        path = outdir / f"centreline_uniform_N{n}.xyz"
        write_points_xyz(path, rs)
        paths[n] = path
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--outdir",
        type=Path,
        default=None,
        help="run output directory (default: Outputs_Ruban/ruban_r0154_ridgerunner_run_YYYYMMDD)",
    )
    ap.add_argument("--tube-radius", type=float, default=DEFAULT_TUBE_RADIUS)
    ap.add_argument("--threads", type=int, default=DEFAULT_THREADS)
    ap.add_argument(
        "--seed-xyz",
        type=Path,
        default=None,
        help="optional override seed .xyz (default: already copied centreline_raw_N512.xyz)",
    )
    ap.add_argument("--skip-multistart", action="store_true")
    ap.add_argument("--skip-convergence", action="store_true")
    ap.add_argument("--smoke", action="store_true", help="tiny step counts for plumbing check")
    args = ap.parse_args(argv)

    out_root = BUNDLE / "Outputs_Ruban"
    out_root.mkdir(parents=True, exist_ok=True)
    run_dir = args.outdir or (out_root / f"ruban_r0154_ridgerunner_run_{datetime.now().strftime('%Y%m%d')}")
    run_dir.mkdir(parents=True, exist_ok=True)
    work = run_dir / "work"
    work.mkdir(exist_ok=True)
    run_log = run_dir / "run_log.txt"
    if not run_log.exists():
        run_log.write_text("", encoding="utf-8")

    tube_radius = float(args.tube_radius)
    threads = int(args.threads)
    exe = configure_rr_env(threads)
    rr_repo = BUNDLE.parents[3] / "ridgerunner"
    log_line(run_log, f"run_dir={run_dir}")
    log_line(run_log, f"ridgerunner_exe={exe}")
    log_line(run_log, f"tube_radius_a={tube_radius} (D={2*tube_radius})")
    log_line(run_log, f"threads={threads}")
    log_line(run_log, f"ridgerunner_git={git_hash(rr_repo)}")
    log_line(
        run_log,
        "SST Canon v0.8.36 gate values taken from certification prompt; "
        "not re-verified against Canon text in this run.",
    )

    # Seed
    seed_xyz = args.seed_xyz or (run_dir / "centreline_raw_N512.xyz")
    if not seed_xyz.is_file():
        raise FileNotFoundError(seed_xyz)
    raw_pts = load_points(seed_xyz)
    if len(raw_pts) != 512:
        raise ValueError(f"expected N=512, got {len(raw_pts)}")
    write_topology_sidecar(run_dir / "topology_sidecar.json", raw_pts)
    log_line(run_log, f"seed_sha256={sha256_file(seed_xyz)} N={len(raw_pts)}")

    if args.smoke:
        stage_plan = [
            ("coarse", ["--EqOn", "-s", "50", "--StopResidual=0.5"]),
            ("eq", ["--EqForceOn", "-s", "100", "--StopResidual=0.2"]),
            ("polish", ["--EqOn", "-s", "100", "--StopResidual=0.05"]),
        ]
        ms_args = ["--EqOn", "-s", "50", "--StopResidual=0.5"]
        conv_args = ["--EqOn", "-s", "80", "--StopResidual=0.2"]
    else:
        stage_plan = [
            ("coarse", ["--EqOn", "-s", "5000", "--StopResidual=0.05"]),
            ("eq", ["--EqForceOn", "-s", "20000", "--StopResidual=0.005"]),
            ("polish", ["--EqOn", "-s", "20000", "--StopResidual=0.005"]),
        ]
        ms_args = ["--EqOn", "-s", "8000", "--StopResidual=0.005"]
        conv_args = ["--EqOn", "-s", "12000", "--StopResidual=0.005"]

    # Primary three-stage
    current_txt = work / "primary_seed.txt"
    write_points_xyz(current_txt, raw_pts)
    primary_metrics: dict[str, Any] | None = None
    for tag, extra in stage_plan:
        stage_dir = work / f"primary_{tag}"
        metrics = run_rr_on_txt(
            txt_path=current_txt,
            workdir=stage_dir,
            tag=tag,
            rr_args=extra,
            tube_radius=tube_radius,
            threads=threads,
            run_log=run_log,
            exe=exe,
        )
        primary_metrics = metrics
        out_txt = metrics.get("out_txt")
        if not out_txt or not Path(out_txt).is_file():
            log_line(run_log, f"PRIMARY STAGE {tag} failed to produce geometry")
            break
        current_txt = Path(out_txt)

    if primary_metrics is None or not primary_metrics.get("out_txt"):
        status, justification = assign_status(is_seed_only=True)
        (run_dir / "STATUS.txt").write_text(
            status + "\n\n" + justification + "\n", encoding="utf-8"
        )
        log_line(run_log, "ABORT: primary polish failed")
        return 1

    polish_txt = Path(primary_metrics["out_txt"])
    polish_pts = load_points(polish_txt)
    write_points_xyz(run_dir / "centreline_polished.xyz", polish_pts)
    shutil.copy2(polish_txt, run_dir / "centreline_polished.txt")

    # Contact skeleton
    struts_path = Path(primary_metrics.get("final_struts") or "")
    contact = parse_struts_file(struts_path)
    rr_dir = Path(primary_metrics.get("rr_dir") or "")
    rcond = last_rcond(rr_dir) if rr_dir else None
    # cond(A) ≈ 1/rcond when rcond is reciprocal condition number
    cond_a = (1.0 / rcond) if (rcond is not None and rcond > 0) else None
    contact_out = {
        "source_struts_file": str(struts_path) if struts_path else None,
        "n_struts": contact["n_struts"],
        "n_kinks": contact["n_kinks"],
        "struts": contact["struts"],
        "kinks": contact["kinks"],
        "rcond": rcond,
        "cond_A": cond_a,
        "multipliers_note": (
            "lambda/mu columns included when present in .final.struts; "
            "otherwise only combinatorial contact indices are available."
        ),
    }
    (run_dir / "contact_skeleton.json").write_text(
        json.dumps(contact_out, indent=2) + "\n", encoding="utf-8"
    )

    # Uniform resample copies (do not overwrite audit geometry)
    resample_copies(polish_pts, run_dir)
    log_line(run_log, "wrote uniform N=300/600/1200 resample copies")

    # Multi-start
    multistart_rops: list[float] = []
    multistart_records: list[dict[str, Any]] = []
    base_rop = float(primary_metrics.get("rop_rad") or ropelength(length_of(polish_pts), tube_radius))
    multistart_rops.append(base_rop)
    if not args.skip_multistart:
        for i, seed in enumerate((101, 202, 303), start=1):
            pert = perturb_points(raw_pts, scale=1e-3 * tube_radius, seed=seed)
            ptxt = work / f"multistart_{i}_seed.txt"
            write_points_xyz(ptxt, pert)
            m = run_rr_on_txt(
                txt_path=ptxt,
                workdir=work / f"multistart_{i}",
                tag=f"ms{i}",
                rr_args=ms_args,
                tube_radius=tube_radius,
                threads=threads,
                run_log=run_log,
                exe=exe,
            )
            rop = m.get("rop_rad")
            if rop is not None:
                multistart_rops.append(float(rop))
            multistart_records.append(
                {
                    "index": i,
                    "perturbation_seed": seed,
                    "rop_rad": rop,
                    "residual": m.get("residual"),
                    "metrics_path": m.get("metrics_path"),
                }
            )

    # Convergence study N=600 / N=1200 independent re-relax
    conv_records: dict[str, Any] = {}
    rop_600 = rop_1200 = None
    if not args.skip_convergence:
        for n in (600, 1200):
            rs = resample_closed(polish_pts, n)
            txt = work / f"conv_N{n}_seed.txt"
            write_points_xyz(txt, rs)
            m = run_rr_on_txt(
                txt_path=txt,
                workdir=work / f"conv_N{n}",
                tag=f"n{n}",
                rr_args=conv_args,
                tube_radius=tube_radius,
                threads=threads,
                run_log=run_log,
                exe=exe,
            )
            rop = m.get("rop_rad")
            if n == 600:
                rop_600 = float(rop) if rop is not None else None
            else:
                rop_1200 = float(rop) if rop is not None else None
            conv_records[f"N{n}"] = {
                "rop_rad": rop,
                "residual": m.get("residual"),
                "strutcount": m.get("strutcount"),
                "metrics_path": m.get("metrics_path"),
                "n_vertices": n,
            }

    # Residuals / gates
    st = edge_length_stats(polish_pts)
    chi = primary_metrics.get("residual")
    chi_f = float(chi) if chi is not None else None
    gate_result = evaluate_gates(
        chi_kkt=chi_f,
        rop=base_rop,
        rop_reference=GILBERT_ROP_RAD_3_1,
        multistart_rops=multistart_rops,
        rop_600=rop_600,
        rop_1200=rop_1200,
        ell_ratio=st["ell_ratio"],
        ell_cv=st["ell_cv"],
    )
    residual_converged = bool(primary_metrics.get("residual_converged"))
    status, justification = assign_status(
        residual_converged=residual_converged,
        chi_kkt=chi_f,
        gate_result=gate_result,
        has_contact_set=contact["n_struts"] > 0 or contact["n_kinks"] > 0,
    )

    residuals = {
        "chi_KKT": chi_f,
        "chi_KKT_definition": "Ridgerunner projected-force residual (residual.dat)",
        "eps_Rop": gate_result.get("eps_Rop"),
        "eps_multistart": gate_result.get("eps_multistart"),
        "eps_600_to_1200": gate_result.get("eps_600_to_1200"),
        "ell_max_over_ell_min": st["ell_ratio"],
        "CV_ell": st["ell_cv"],
        "edge_stats": st,
        "gates": gate_result,
        "residual_converged": residual_converged,
        "stop_reason": primary_metrics.get("stop_reason"),
        "multistart": multistart_records,
        "convergence": conv_records,
        "primary_metrics_path": primary_metrics.get("metrics_path"),
    }
    (run_dir / "residuals.json").write_text(
        json.dumps(residuals, indent=2) + "\n", encoding="utf-8"
    )

    L = float(primary_metrics.get("length") or st["length"])
    thi = primary_metrics.get("thickness")
    rop_report = {
        "L": L,
        "tube_radius_a": tube_radius,
        "diameter_D": 2.0 * tube_radius,
        "thickness_convention": "radius (a = TubeRadius)",
        "Rop_rad": base_rop,
        "Rop_definition": "L / a  (octrope/Ridgerunner ropelength)",
        "thickness_observed": thi,
        "gilbert_3_1_Rop_rad_reference": GILBERT_ROP_RAD_3_1,
        "gilbert_note": GILBERT_NOTE,
        "r0_supporting_torus": 0.154,
        "xi_physical_core": None,
        "xi_note": "r0 is supporting-torus minor radius, NOT physical core xi",
        "n_vertices_audit": len(polish_pts),
    }
    (run_dir / "ropelength_report.json").write_text(
        json.dumps(rop_report, indent=2) + "\n", encoding="utf-8"
    )

    (run_dir / "STATUS.txt").write_text(
        f"{status}\n\n{justification}\n", encoding="utf-8"
    )
    log_line(run_log, f"STATUS={status}")
    log_line(run_log, f"Rop_rad={base_rop} chi_KKT={chi_f} struts={contact['n_struts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
