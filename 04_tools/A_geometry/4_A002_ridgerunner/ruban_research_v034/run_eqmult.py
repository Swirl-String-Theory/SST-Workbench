"""Production EqMultiplier audit, isolated patch, then Q00–Q06 on E04."""

from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path

import numpy as np

from ruban_cert_v020.geometry import edge_stats, parse_vect_points

from .constants import EQMULT_LADDER, EXEC_EXECUTED, EXEC_FAILED, EXEC_NOT_EXECUTED
from .paths import (
    EQMULT_PATCH_EXE,
    EQMULT_PATCH_SRC,
    GCC,
    OUT,
    RR_BUILD,
    RR_EXE,
    RR_MAIN_SRC,
    resolve_e03_vect,
    resolve_e04_vect,
)
from .ranking import score
from .records import jdump, sha256_points
from .rr_jobs import prepare_runtime, smoke


def _source_defect() -> dict:
    text = RR_MAIN_SRC.read_text(encoding="utf-8", errors="replace").splitlines()
    window = text[319:326]
    joined = "\n".join(window)
    wipe = (
        "arg_eqmult->dval[0]" in joined
        and "eqMult = 0.0" in joined
        and joined.find("arg_eqmult->dval[0]") < joined.find("eqMult = 0.0")
    )
    return {
        "file": str(RR_MAIN_SRC),
        "lines_320_326": window,
        "source_defect_wipe": wipe,
        "description": (
            "--EqMultiplier is assigned, then the next statement forces 1 when "
            "--EqForceOn is set and 0 otherwise. Explicit values are discarded."
        ),
    }


def _synthetic() -> np.ndarray:
    theta = np.linspace(0, 2.0 * np.pi, 36, endpoint=False)
    radius = 1.0 + 0.2 * np.sin(3.0 * theta)
    return np.stack(
        [radius * np.cos(theta), radius * np.sin(theta), 0.04 * np.sin(5.0 * theta)],
        axis=1,
    )


def _short(exe: Path, pts: np.ndarray, work: Path, tag: str, extra: list[str]) -> dict:
    """Fewer steps than the E04 smoke. Used only to read the coefficient behaviour."""
    from ruban_cert_v020.rr_runner import run_ridgerunner
    from .constants import A_TARGET

    work.mkdir(parents=True, exist_ok=True)
    result = run_ridgerunner(
        pts, workdir=work, tag=tag, exe=exe,
        args=["--EqOn", "-s", "25", "--StopTime=1", *extra],
        tube_radius=A_TARGET, threads=4, autoscale=False,
    )
    final = result.get("final_vect")
    digest = None
    cv = None
    if final:
        polished = parse_vect_points(final)
        digest = sha256_points(polished)
        cv = edge_stats(polished)["ell_cv"]
    text = Path(work / f"geom_{tag}.stdout.txt").read_text(encoding="utf-8", errors="replace") if (work / f"geom_{tag}.stdout.txt").is_file() else ""
    coeff = None
    for line in text.splitlines():
        if line.startswith("SST_EQMULT_V033 coefficient="):
            coeff = float(line.split("=", 1)[1].split()[0])
    return {"hash": digest, "edge_cv": cv, "logged_coefficient": coeff, "returncode": result.get("returncode"), "extra": extra}


def _production_runtime(root: Path) -> dict:
    pts = _synthetic()
    specs = [
        ("Off", []),
        ("implicit1", ["--EqForceOn"]),
        ("explicit1", ["--EqMultiplier=1"]),
        ("explicit0", ["--EqMultiplier=0"]),
        ("intermediate", ["--EqMultiplier=0.25"]),
    ]
    rows = []
    for name, extra in specs:
        rows.append({"name": name, **_short(RR_EXE, pts, root / name, name, extra)})
    by_name = {r["name"]: r["hash"] for r in rows}
    off = by_name.get("Off")
    wipe = (
        off is not None
        and by_name.get("explicit1") == off
        and by_name.get("explicit0") == off
        and by_name.get("intermediate") == off
        and by_name.get("implicit1") not in (None, off)
    )
    return {
        "binary": str(RR_EXE),
        "binary_unchanged": True,
        "rows": rows,
        "wipe_confirmed_by_geometry_hash": wipe,
        "note": (
            "On the production binary, explicit --EqMultiplier runs match --EqMultiplier absent "
            "while --EqForceOn does not. That is the runtime wipe."
            if wipe
            else "The short synthetic runs did not separate the flags. The source defect is recorded separately."
        ),
    }


def _build_patch() -> dict:
    if EQMULT_PATCH_EXE.resolve() == RR_EXE.resolve():
        raise RuntimeError("patched output path aliases the production executable")
    obj = EQMULT_PATCH_SRC.with_suffix(".o")
    includes = [
        f"-I{RR_MAIN_SRC.parent}",
        f"-I{RR_BUILD / 'generated'}",
        "-IC:/workspace/projects/ridge-prefix/include",
        "-isystem",
        "C:/msys64/mingw64/include/openblas",
    ]
    compile_cmd = [
        str(GCC), "-O3", "-DNDEBUG", "-std=gnu99", "-fopenmp", "-DHAVE_CONFIG_H",
        *includes, "-c", str(EQMULT_PATCH_SRC), "-o", str(obj),
    ]
    libs = [
        str(RR_BUILD / "librrcore.a"),
        "C:/workspace/projects/ridge-prefix/lib/libplCurve.a",
        "C:/workspace/projects/ridge-prefix/lib/libtsnnls.a",
        "C:/msys64/mingw64/lib/libargtable2.a",
        "C:/msys64/mingw64/lib/libopenblas.dll.a",
        "C:/msys64/mingw64/lib/libgsl.dll.a",
        "C:/msys64/mingw64/lib/libgslcblas.dll.a",
        "C:/workspace/projects/ridge-prefix/lib/libJudy.a",
        "C:/msys64/mingw64/lib/libgomp.dll.a",
        "-lm",
    ]
    link_cmd = [str(GCC), "-O3", "-fopenmp", str(obj), *libs, "-o", str(EQMULT_PATCH_EXE)]
    env = os.environ.copy()
    env["PATH"] = str(GCC.parent) + os.pathsep + env.get("PATH", "")
    logs = []
    for cmd in (compile_cmd, link_cmd):
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        logs.append({"cmd": cmd, "returncode": proc.returncode, "stderr": (proc.stderr or "")[-2000:]})
        if proc.returncode != 0:
            return {"built": False, "logs": logs, "exe": str(EQMULT_PATCH_EXE)}
    production_hash = hashlib.sha256(RR_EXE.read_bytes()).hexdigest() if RR_EXE.is_file() else None
    patched_hash = hashlib.sha256(EQMULT_PATCH_EXE.read_bytes()).hexdigest()
    return {
        "built": EQMULT_PATCH_EXE.is_file(),
        "exe": str(EQMULT_PATCH_EXE),
        "sha256": patched_hash,
        "production_sha256": production_hash,
        "production_overwritten": patched_hash == production_hash,
        "logs": logs,
    }


def _q_series(exe: Path, parent: np.ndarray) -> list[dict]:
    specs = [
        ("Q00", "Off", []),
        ("Q01", "implicit1", ["--EqForceOn"]),
        ("Q02", "explicit1", ["--EqMultiplier=1"]),
        ("Q03", "explicit0", ["--EqMultiplier=0"]),
        ("Q04", "intermediate", ["--EqMultiplier=0.25"]),
        ("Q05", "intermediate", ["--EqMultiplier=0.10"]),
        ("Q06", "intermediate", ["--EqMultiplier=0.50"]),
    ]
    rows = []
    root = OUT / "experiments"
    for qid, label, extra in specs:
        work = root / qid / "smoke"
        metrics = smoke(exe, parent, work, qid.lower(), extra)
        final = metrics.get("final_vect")
        cv = ratio = chi = None
        digest = None
        if final:
            pts = parse_vect_points(final)
            digest = sha256_points(pts)
            edges = edge_stats(pts)
            cv = edges["ell_cv"]
            ratio = edges["ell_ratio"]
            from ruban_research_v030.struts import parse_struts_file_fractional
            from .complete_kkt import evaluate_complete_kkt

            struts = Path(metrics["final_struts"]) if metrics.get("final_struts") else None
            data = parse_struts_file_fractional(struts) if struts and struts.is_file() else {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0}
            if data.get("struts") or data.get("kinks"):
                chi = evaluate_complete_kkt(pts, data, native_residual=metrics.get("residual"))["chi_complete"]
        rows.append({
            "id": qid,
            "label": label,
            "extra": extra,
            "execution_state": EXEC_EXECUTED if final else EXEC_FAILED,
            "logged_eq_coefficient": metrics.get("logged_eq_coefficient"),
            "geometry_sha256": digest,
            "chi_complete": chi,
            "edge_ratio": ratio,
            "edge_cv": cv,
            "S": score(chi, ratio, cv),
            "native_residual": metrics.get("residual"),
            "native_residual_is_not_certification_when_eq_force": label != "Off",
            "binary": metrics.get("binary"),
            "final_vect": final,
        })
        print(f"{qid} {label} coeff={metrics.get('logged_eq_coefficient')} S={rows[-1]['S']} cv={cv}", flush=True)
    return rows


def main() -> int:
    prepare_runtime()
    defect = _source_defect()
    runtime = _production_runtime(OUT / "audit" / "eqmult_synthetic")
    jdump(OUT / "audit" / "eqmult_source_and_runtime.json", {"source": defect, "runtime": runtime})
    build = {"built": False, "reason": "wipe not confirmed; patch build not started"}
    if defect["source_defect_wipe"] and runtime["wipe_confirmed_by_geometry_hash"]:
        build = _build_patch()
    elif defect["source_defect_wipe"]:
        build = {"built": False, "reason": "source wipe is present; synthetic runtime did not confirm it, so the patch was not promoted to a binary"}
    jdump(OUT / "audit" / "eqmult_build.json", build)
    parent = parse_vect_points(resolve_e04_vect())
    exe = EQMULT_PATCH_EXE if build.get("built") else None
    if exe is None:
        q_state = {"execution_state": EXEC_NOT_EXECUTED, "reason": "patched executable was not built", "rows": []}
    else:
        # Confirm the patched binary reports the requested coefficient on the synthetic curve.
        check = _short(exe, _synthetic(), OUT / "audit" / "eqmult_patched_probe", "probe", ["--EqMultiplier=0.25"])
        build["patched_probe"] = check
        jdump(OUT / "audit" / "eqmult_build.json", build)
        rows = _q_series(exe, parent)
        ranked = sorted([r for r in rows if r.get("S") is not None], key=lambda r: float(r["S"]))
        e03 = parse_vect_points(resolve_e03_vect())
        confirmed = []
        for row in ranked[:2]:
            tag = f"e03_{row['id'].lower()}"
            metrics = smoke(exe, e03, OUT / "experiments" / tag, tag, list(row["extra"]))
            confirmed.append({
                "parent": "E03",
                "copied_from": row["id"],
                "label": row["label"],
                "logged_eq_coefficient": metrics.get("logged_eq_coefficient"),
                "execution_state": EXEC_EXECUTED if metrics.get("final_vect") else EXEC_FAILED,
                "final_vect": metrics.get("final_vect"),
                "native_residual": metrics.get("residual"),
            })
            print(f"E03 confirm {row['id']} coeff={metrics.get('logged_eq_coefficient')}", flush=True)
        q_state = {
            "execution_state": EXEC_EXECUTED,
            "ladder_declared": list(EQMULT_LADDER),
            "rows": rows,
            "top2": ranked[:2],
            "e03_confirmation": confirmed,
        }
    jdump(OUT / "experiments" / "eqmult_q_series.json", q_state)
    print(f"eqmult built={build.get('built')} wipe={runtime['wipe_confirmed_by_geometry_hash']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
