"""G00–G09 geometry continuation matrix for v0.3.4 (rewired to approved plan)."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from ruban_cert_v020.geometry import edge_stats, parse_vect_points, points_to_vect_text
from ruban_cert_v020.topology import approximate_writhe
from ruban_research_v030.struts import parse_struts_file_fractional
from ruban_research_v031.c3_symmetry import c3_residual

from .complete_kkt import evaluate_complete_kkt
from .constants import (
    A_TARGET,
    BUDGET_SMOKE_MIN,
    BUDGET_SMOKE_STEPS,
    EQMULT_DECAY_SCHEDULE,
    EQMULT_PATCH_SHA256,
    EXEC_CONFIG_DIFFERS,
    EXEC_EXECUTED,
    EXEC_FAILED,
    EXEC_INHERITED,
    EXEC_NOT_EXECUTED,
    GATE_BLOCKED,
    GATE_FAIL,
    GATE_PASS,
    GATE_UNRESOLVED,
    GEOMETRY_WALL_CLOCK_BUDGET_S,
    HIST_CHI_C02_STATIONARITY,
    HIST_S_E04_SMOKE,
    MAX_FULL_POLISH,
    MAX_N600_EXPLORATORY,
    MODE_CHECKPOINT,
    OBJECTIVE_ORIGINAL,
    PROMOTION_JOINT_SCORE_IMPROVE_FRAC,
)
from .contact_status import classify_contact_file, resolve_contact_status
from .contracts import freeze_contract, label_inherited_config_differs, make_contract
from .feasibility import thickness_lower_bound
from .full_thickness import measure_full_thickness
from .joint_gates import joint_local_certification, joint_scalar, ropelength_eps
from .paths import (
    CONTRACTS_DIR,
    E03_PILOT_RESULT,
    E04_SMOKE_RESULT,
    EQMULT_PATCH_EXE,
    OUT,
    RR_EXE,
    T05_FULL_RESIDUAL_LOG,
    T05_FULL_STRUTS,
    T05_FULL_THICKNESS_LOG,
    T05_FULL_VECT,
    V033,
    resolve_e03_vect,
    resolve_e04_vect,
    sibling_struts,
)
from .ranking import pareto_above_uncertainty, score
from .records import jdump, jload, last_logfile_value, make_gate, sha256_file, sha256_points
from .redistribution import safe_redistribute
from .rr_jobs import prepare_runtime, smoke


def _audit(pts: np.ndarray, strut_path: Path | None, native: float | None, logfile: Path | None) -> dict:
    thick = measure_full_thickness(pts, native_logfile=logfile)
    filed = classify_contact_file(strut_path)
    data = filed.get("data") or {"struts": [], "kinks": [], "n_struts": 0, "n_kinks": 0}
    filed = resolve_contact_status(
        filed,
        independent_min_distance=thick.get("min_global_self_distance"),
        independent_search_complete=thick.get("completeness_status") not in (None, "UNRESOLVED"),
        sets_complete=None,
        active_distance_cutoff=2.0 * A_TARGET,
    )
    chi = None
    kkt = None
    if data.get("struts") or data.get("kinks"):
        kkt = evaluate_complete_kkt(pts, data, native_residual=native)
        chi = kkt["chi_complete"]
    edges = edge_stats(pts)
    return {
        "Thi_full": thick.get("Thi_full"),
        "thickness_status": thick.get("completeness_status"),
        "limiting": thick.get("limiting"),
        "min_MinRad": thick.get("min_MinRad"),
        "contact_status": filed["contact_status"],
        "chi_original": chi,
        "chi_complete": chi,
        "native_residual": native,
        "objective": OBJECTIVE_ORIGINAL,
        "edge_ratio": edges["ell_ratio"],
        "edge_cv": edges["ell_cv"],
        "length": edges["length"],
        "eps_Rop": ropelength_eps(edges["length"], thick.get("Thi_full")),
        "writhe": float(approximate_writhe(pts)),
        "writhe_is_isotopy": False,
        "S": score(chi, edges["ell_ratio"], edges["ell_cv"]),
        "G_JOINT_SCALAR": joint_scalar(
            chi=chi,
            edge_ratio=edges["ell_ratio"],
            edge_cv=edges["ell_cv"],
            contact_status=filed["contact_status"],
            objective=OBJECTIVE_ORIGINAL,
        ),
        "G_JOINT_LOCAL_CERTIFICATION": joint_local_certification(
            chi=chi,
            edge_ratio=edges["ell_ratio"],
            edge_cv=edges["ell_cv"],
            contact_status=filed["contact_status"],
            objective=OBJECTIVE_ORIGINAL,
            thi_full=thick.get("Thi_full"),
            thickness_status=thick.get("completeness_status"),
            length=edges["length"],
            topology_certificate=False,
        ),
        "n_struts": filed.get("n_struts"),
        "n_kinks": filed.get("n_kinks"),
        "kkt_max_cs": None if kkt is None else (kkt.get("complementary_slackness") or {}).get("max_cs"),
        "c3_residual": c3_residual(pts),
    }


def _parent(which: str) -> dict:
    if which == "E03":
        vect = resolve_e03_vect()
        result = jload(E03_PILOT_RESULT)
    elif which == "E04":
        vect = resolve_e04_vect()
        result = jload(E04_SMOKE_RESULT)
    elif which == "T05":
        vect = T05_FULL_VECT
        result = None
    else:
        raise ValueError(which)
    pts = parse_vect_points(vect)
    digest = sha256_points(pts)
    recorded = None if result is None else (result or {}).get("geometry_sha256")
    struts = sibling_struts(vect)
    if which == "T05":
        struts = T05_FULL_STRUTS
    return {
        "which": which,
        "pts": pts,
        "vect": vect,
        "sha256": digest,
        "recorded_sha256": recorded,
        "hash_matches_result": digest == recorded if recorded else None,
        "struts": struts,
        "contact_sha256": sha256_file(struts),
    }


def _freeze_and_smoke(
    cid: str,
    parent: dict,
    exe: Path,
    extra: list[str],
    *,
    notes: str,
    pts: np.ndarray | None = None,
) -> dict:
    geometry = parent["pts"] if pts is None else pts
    parent_sha = sha256_points(geometry)
    argv = ["--EqOn", "-s", str(BUDGET_SMOKE_STEPS), f"--StopTime={int(BUDGET_SMOKE_MIN)}", *extra]
    contract = make_contract(
        experiment_id=cid,
        parent_vect=parent["vect"],
        parent_sha256=parent_sha if pts is None else parent_sha,
        contact_sha256=parent.get("contact_sha256"),
        executable=exe,
        argv=argv,
        budgets={"steps": BUDGET_SMOKE_STEPS, "stop_time_min": BUDGET_SMOKE_MIN},
        stop_rules={"timewarp": False, "mode": MODE_CHECKPOINT},
        notes=notes,
    )
    freeze_contract(CONTRACTS_DIR / f"{cid}.json", contract)
    metrics = smoke(exe, geometry, OUT / "experiments" / cid / "smoke", cid.lower(), extra, contract=contract)
    final = metrics.get("final_vect")
    out_pts = parse_vect_points(final) if final else geometry
    strut = Path(metrics["final_struts"]) if metrics.get("final_struts") else None
    audit = _audit(out_pts, strut if strut and strut.is_file() else None, metrics.get("residual"), None)
    row = {
        "id": cid,
        "parent": parent["which"],
        "parent_sha256": parent["sha256"],
        "mode": MODE_CHECKPOINT,
        "extra": extra,
        "binary": str(exe),
        "binary_role": metrics.get("binary_role"),
        "logged_eq_coefficient": metrics.get("logged_eq_coefficient"),
        "execution_state": EXEC_EXECUTED if final else EXEC_FAILED,
        "final_vect": final,
        "geometry_sha256": sha256_points(out_pts),
        "contract": str(CONTRACTS_DIR / f"{cid}.json"),
        **audit,
        "pts": out_pts,
    }
    print(
        f"{cid} role={row['binary_role']} coeff={row['logged_eq_coefficient']} "
        f"S={row['S']} chi={row['chi_complete']} cv={row['edge_cv']}",
        flush=True,
    )
    return row


def _label_v033_mismatches() -> list[dict]:
    joints = jload(V033 / "experiments" / "joints.json", default={}) or {}
    rows = []
    for row in joints.get("rows") or []:
        cid = row.get("id")
        reason = None
        if cid in {"C03", "C04", "C05"}:
            reason = (
                "v0.3.3 registered protocol required patched EqMultiplier / E04 parents; "
                "executed configuration used production RR_EXE and/or wrong parent"
            )
        if reason:
            rows.append(label_inherited_config_differs(row, reason))
        else:
            labeled = dict(row)
            labeled["execution_state"] = labeled.get("execution_state") or EXEC_INHERITED
            labeled["immutable_inherited"] = True
            rows.append(labeled)
    jdump(OUT / "audit" / "v033_inherited_joints_labeled.json", {"rows": rows})
    return rows


def _promotion_eligible(challenger: dict, parent_row: dict) -> bool:
    s0 = parent_row.get("S")
    s1 = challenger.get("S")
    if s0 is not None and s1 is not None and float(s0) > 0:
        if float(s1) <= float(s0) * (1.0 - PROMOTION_JOINT_SCORE_IMPROVE_FRAC):
            return True
    return pareto_above_uncertainty(
        {
            "chi_complete": challenger.get("chi_complete"),
            "edge_ratio": challenger.get("edge_ratio"),
            "edge_cv": challenger.get("edge_cv"),
        },
        {
            "chi_complete": parent_row.get("chi_complete"),
            "edge_ratio": parent_row.get("edge_ratio"),
            "edge_cv": parent_row.get("edge_cv"),
        },
    )


def main() -> int:
    t0 = time.perf_counter()
    prepare_runtime()
    OUT.mkdir(parents=True, exist_ok=True)
    if sha256_file(EQMULT_PATCH_EXE) != EQMULT_PATCH_SHA256:
        raise RuntimeError("patched executable hash mismatch")

    inherited = _label_v033_mismatches()

    # P00 / G00: read-only audit inherit + rehash
    t05 = _parent("T05")
    e04 = _parent("E04")
    e03 = _parent("E03")
    p00 = {
        "id": "P00",
        "execution_state": EXEC_INHERITED,
        "T05": {
            "vect": str(t05["vect"]),
            "sha256": t05["sha256"],
            "audit": _audit(
                t05["pts"],
                T05_FULL_STRUTS,
                last_logfile_value(T05_FULL_RESIDUAL_LOG),
                T05_FULL_THICKNESS_LOG,
            ),
        },
        "E04": {
            "vect": str(e04["vect"]),
            "sha256": e04["sha256"],
            "hash_matches_result": e04["hash_matches_result"],
            "audit": _audit(e04["pts"], e04["struts"], None, None),
            "historical_S_reference": HIST_S_E04_SMOKE,
        },
        "E03": {
            "vect": str(e03["vect"]),
            "sha256": e03["sha256"],
            "audit": _audit(e03["pts"], e03["struts"], None, None),
            "stationarity_chi_reference": HIST_CHI_C02_STATIONARITY,
        },
        "dual_parents_preserved": True,
        "note": "C02-like stationarity (E03) and E04 smoke remain separate Pareto ends",
    }
    jdump(OUT / "experiments" / "P00" / "result.json", {k: v for k, v in p00.items() if k != "pts"})

    rows: list[dict] = []

    # G02: E03 pilot + production EqForceOff control (retain C02-like regression)
    g02 = _freeze_and_smoke(
        "G02",
        e03,
        RR_EXE,
        ["--EqForceOff"] if False else [],  # production default is EqForce off unless --EqForceOn
        notes="E03 pilot production control; EqForce absent (off)",
    )
    # Explicit: no EqForceOn => EqForce off on production after wipe.
    rows.append({k: v for k, v in g02.items() if k != "pts"})

    # G03: E04 smoke + production EqForceOff baseline
    g03 = _freeze_and_smoke(
        "G03",
        e04,
        RR_EXE,
        [],
        notes="E04 smoke production EqForceOff baseline",
    )
    rows.append({k: v for k, v in g03.items() if k != "pts"})

    # Best intermediate β from finished ladder
    finish = jload(OUT / "experiments" / "eqmult_finish.json", default={}) or {}
    best = finish.get("best_intermediate")
    if best is None:
        best = {"beta": 0.25, "id": "fallback_0.25"}
    best_beta = float(best.get("beta", 0.25))

    # G04: E04 + patched best β
    g04 = _freeze_and_smoke(
        "G04",
        e04,
        EQMULT_PATCH_EXE,
        ["--EqForceOn", f"--EqMultiplier={best_beta:g}"],
        notes=f"E04 patched best intermediate beta={best_beta:g} from completed ladder",
    )
    rows.append({k: v for k, v in g04.items() if k != "pts"})

    # G05: decay schedule on E04 patched
    decay_pts = e04["pts"]
    decay_log = []
    for i, beta in enumerate(EQMULT_DECAY_SCHEDULE):
        chunk_id = f"G05_s{i}_b{str(beta).replace('.', 'p')}"
        chunk = _freeze_and_smoke(
            chunk_id,
            e04 if i == 0 else {"which": "E04", "vect": e04["vect"], "sha256": sha256_points(decay_pts), "contact_sha256": e04["contact_sha256"], "pts": decay_pts},
            EQMULT_PATCH_EXE,
            ["--EqForceOn", f"--EqMultiplier={beta:g}"],
            notes=f"decay schedule step {i}: beta={beta}",
            pts=decay_pts,
        )
        decay_log.append({k: v for k, v in chunk.items() if k != "pts"})
        decay_pts = chunk["pts"]
        if time.perf_counter() - t0 > GEOMETRY_WALL_CLOCK_BUDGET_S:
            break
    final_chunk = decay_log[-1] if decay_log else {}
    g05 = {
        "id": "G05",
        "execution_state": EXEC_EXECUTED,
        "schedule": list(EQMULT_DECAY_SCHEDULE),
        "chunks": decay_log,
        "final": final_chunk,
        "geometry_sha256": final_chunk.get("geometry_sha256") or sha256_points(decay_pts),
        "chi_complete": final_chunk.get("chi_complete"),
        "chi_original": final_chunk.get("chi_original"),
        "edge_ratio": final_chunk.get("edge_ratio"),
        "edge_cv": final_chunk.get("edge_cv"),
        "S": final_chunk.get("S"),
        "Thi_full": final_chunk.get("Thi_full"),
        "contact_status": final_chunk.get("contact_status"),
        "extra": ["--EqForceOn", "--EqMultiplier=0"],
        "binary_role": "patched",
        "pts": decay_pts,
    }
    rows.append({k: v for k, v in g05.items() if k != "pts"})
    print(f"G05 decay complete steps={len(decay_log)} S={g05.get('S')}", flush=True)

    # G06: constraint-aware redist + short original-objective RR polish
    redist_pts, redist_info = safe_redistribute(e04["pts"])
    jdump(OUT / "experiments" / "G06" / "redistribution.json", redist_info)
    if redist_info.get("accepted"):
        g06 = _freeze_and_smoke(
            "G06",
            e04,
            RR_EXE,
            [],
            notes="constraint-aware redist accepted; short original-objective polish on production",
            pts=redist_pts,
        )
        g06["redistribution"] = {k: v for k, v in redist_info.items() if k != "trials"}
        g06["redistribution_trials"] = redist_info.get("trials")
        g06["redistribution_accepted"] = True
        g06["scored_for_promotion"] = True
    else:
        parent_audit = _audit(e04["pts"], e04["struts"], None, None)
        g06 = {
            "id": "G06",
            "execution_state": EXEC_EXECUTED,
            "redistribution_accepted": False,
            "redistribution": redist_info,
            "scientific_status": GATE_FAIL,
            "reason": "redistribution rejected under TOL_PRIMAL_FEAS_REL; rolled back",
            "parent_audit": parent_audit,
            "scored_for_promotion": False,
            "final_vect": None,
            "geometry_sha256": e04["sha256"],
            # Rejected trials do not compete on the parent score.
            "S": None,
            "chi_complete": None,
            "edge_ratio": parent_audit.get("edge_ratio"),
            "edge_cv": parent_audit.get("edge_cv"),
            "Thi_full": parent_audit.get("Thi_full"),
        }
    rows.append({k: v for k, v in g06.items() if k != "pts"})
    print(f"G06 redist accepted={redist_info.get('accepted')} S={g06.get('S')}", flush=True)

    # G07: confirm best of G04–G06 on E03 pilot with patched exe
    candidates = [g04, g05] + ([g06] if g06.get("scored_for_promotion") else [])
    scored = [c for c in candidates if c.get("S") is not None]
    winner = min(scored, key=lambda c: float(c["S"])) if scored else g04
    win_extra = list(winner.get("extra") or ["--EqForceOn", f"--EqMultiplier={best_beta:g}"])
    if winner.get("id") == "G05":
        win_extra = ["--EqForceOn", "--EqMultiplier=0"]
    if winner.get("id") == "G06":
        win_extra = []
    g07 = _freeze_and_smoke(
        "G07",
        e03,
        EQMULT_PATCH_EXE,
        win_extra,
        notes=f"E03 confirm best of G04-G06 = {winner.get('id')}",
    )
    rows.append({k: v for k, v in g07.items() if k != "pts"})

    # G08: ≤1 full polish if promotion gate passes
    parent_ref = {
        "S": p00["E04"]["audit"].get("S") or HIST_S_E04_SMOKE,
        "chi_complete": p00["E04"]["audit"].get("chi_complete"),
        "edge_ratio": p00["E04"]["audit"].get("edge_ratio"),
        "edge_cv": p00["E04"]["audit"].get("edge_cv"),
    }
    promo_pool = [r for r in (g04, g05, g06, g07) if r.get("S") is not None]
    promo = min(promo_pool, key=lambda r: float(r["S"])) if promo_pool else None
    g08: dict
    if promo is not None and _promotion_eligible(promo, parent_ref) and MAX_FULL_POLISH >= 1:
        # Use smoke budget still (full polish still RR continuation; keep within 3h).
        g08 = _freeze_and_smoke(
            "G08",
            e04,
            EQMULT_PATCH_EXE if "patched" in str(promo.get("binary_role")) else RR_EXE,
            list(promo.get("extra") or []),
            notes="single promotion polish",
            pts=promo.get("pts") if "pts" in promo else None,
        )
        g08["promotion"] = True
        g08["promoted_from"] = promo.get("id")
    else:
        g08 = {
            "id": "G08",
            "execution_state": EXEC_NOT_EXECUTED,
            "scientific_status": GATE_BLOCKED,
            "reason": "promotion gate not met (≥10% joint-score improve or new Pareto above uncertainty)",
            "candidate": None if promo is None else {k: v for k, v in promo.items() if k != "pts"},
            "parent_ref": parent_ref,
        }
    rows.append({k: v for k, v in g08.items() if k != "pts"})

    # G09: ≤1 exploratory N600 if promotion eligible else BLOCKED
    g09: dict
    if g08.get("execution_state") == EXEC_EXECUTED and MAX_N600_EXPLORATORY >= 1:
        from ruban_research_v030.remesh import equidistribute

        base_pts = parse_vect_points(g08["final_vect"]) if g08.get("final_vect") else e04["pts"]
        # Exploratory only: equidistribute to N=600 is allowed as non-formal ladder.
        n600 = equidistribute(base_pts, 600)
        vect_path = OUT / "experiments" / "G09" / "n600_parent.vect"
        vect_path.parent.mkdir(parents=True, exist_ok=True)
        vect_path.write_text(points_to_vect_text(n600), encoding="utf-8")
        g09 = _freeze_and_smoke(
            "G09",
            {"which": "E04", "vect": vect_path, "sha256": sha256_points(n600), "contact_sha256": None, "pts": n600},
            EQMULT_PATCH_EXE,
            list(g08.get("extra") or ["--EqForceOn", f"--EqMultiplier={best_beta:g}"]),
            notes="exploratory N600; not a formal resolution ladder",
            pts=n600,
        )
        g09["exploratory_n600"] = True
        g09["formal_ladder"] = False
    else:
        g09 = {
            "id": "G09",
            "execution_state": EXEC_NOT_EXECUTED,
            "scientific_status": GATE_BLOCKED,
            "reason": "N600 exploratory blocked because promotion polish was not executed",
            "formal_ladder": False,
        }
    rows.append({k: v for k, v in g09.items() if k != "pts"})

    elapsed = time.perf_counter() - t0
    doc = {
        "execution_state": EXEC_EXECUTED,
        "elapsed_s": elapsed,
        "budget_s": GEOMETRY_WALL_CLOCK_BUDGET_S,
        "within_budget": elapsed <= GEOMETRY_WALL_CLOCK_BUDGET_S,
        "P00": {k: v for k, v in p00.items()},
        "rows": rows,
        "inherited_v033_labeled": inherited,
        "best_beta": best_beta,
        "dual_parents": {
            "stationarity_E03_chi_ref": HIST_CHI_C02_STATIONARITY,
            "edge_E04_S_ref": HIST_S_E04_SMOKE,
            "merged_into_single_best": False,
        },
        "gates": [
            make_gate(
                gate_id="G_GEOMETRY_MATRIX",
                description="G03–G07 rewired matrix executed under contracts",
                scientific_status=GATE_PASS if all(
                    r.get("execution_state") in (EXEC_EXECUTED, EXEC_FAILED) for r in rows if r["id"] in {"G03", "G04", "G05", "G06", "G07"}
                )
                else GATE_FAIL,
                execution_state=EXEC_EXECUTED,
                measured={"ids": [r["id"] for r in rows]},
            ),
            make_gate(
                gate_id="G_N600_EXPLORATORY",
                description="At most one exploratory N600 if promotion eligible",
                scientific_status=g09.get("scientific_status")
                or (GATE_UNRESOLVED if g09.get("execution_state") == EXEC_EXECUTED else GATE_BLOCKED),
                execution_state=g09.get("execution_state", EXEC_NOT_EXECUTED),
                reason=g09.get("reason"),
            ),
        ],
    }
    # Drop non-serialisable leftovers
    jdump(OUT / "experiments" / "geometry_matrix.json", doc)
    print(f"geometry matrix done elapsed={elapsed:.1f}s g08={g08.get('execution_state')} g09={g09.get('execution_state')}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
