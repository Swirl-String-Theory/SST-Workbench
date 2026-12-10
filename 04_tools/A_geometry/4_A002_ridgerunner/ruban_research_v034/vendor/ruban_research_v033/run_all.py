"""v0.3.3 campaign. Hydro does not wait on the EqMultiplier patch."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ruban_research_v033.constants import (  # noqa: E402
    ACTIVE_SET_TOL_LADDER,
    CHI_KKT_MAX,
    EDGE_CV_MAX,
    EDGE_RATIO_MAX,
    EPS_ROP_MAX,
    GILBERT_ROP_RAD_3_1,
    HYDRO_EPS_ABS_ERR_MAX,
    HYDRO_EV_SCALE_MAX,
    HYDRO_PRIMARY_DELTA_RATIO,
    HYDRO_SEGMENT_REL_ERR_MAX,
    LIA_R0_CONVENTION,
    TOL_COMPLEMENTARY_SLACK_REL,
    TOL_CONTACT_ACTIVATION_REL,
    TOL_DUAL_FEAS,
    TOL_GRAD_REL,
    TOL_NATIVE_INDEP_AGREE_ABS,
    TOL_PRIMAL_FEAS_REL,
)
from ruban_research_v033.paths import APP07, OUT, PYTHON313, REPORT_CONTRACT  # noqa: E402
from ruban_research_v033.records import jdump  # noqa: E402


def _python() -> str:
    if PYTHON313.is_file():
        return str(PYTHON313)
    return sys.executable


def scaffold() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    acceptance = {
        "schema": "SST-RUBAN-R0154-ACCEPTANCE-v0.3.3",
        "frozen_before_new_optimisation": True,
        "canon": {
            "source": "SST Canon v0.8.36 MAIN",
            "chi_KKT_max": CHI_KKT_MAX,
            "eps_Rop_max": EPS_ROP_MAX,
            "edge_ratio_max": EDGE_RATIO_MAX,
            "edge_cv_max": EDGE_CV_MAX,
            "gilbert_rop_rad_3_1": GILBERT_ROP_RAD_3_1,
            "unchanged": True,
        },
        "tolerances": {
            "contact_activation_rel": TOL_CONTACT_ACTIVATION_REL,
            "native_indep_agree_abs": TOL_NATIVE_INDEP_AGREE_ABS,
            "primal_feas_rel": TOL_PRIMAL_FEAS_REL,
            "dual_feas": TOL_DUAL_FEAS,
            "complementary_slack_rel": TOL_COMPLEMENTARY_SLACK_REL,
            "grad_rel": TOL_GRAD_REL,
            "active_set_ladder": list(ACTIVE_SET_TOL_LADDER),
            "activation_is_not_argmin_chi": True,
        },
        "hydro": {
            "segment_rel_err_max": HYDRO_SEGMENT_REL_ERR_MAX,
            "ev_scale_max": HYDRO_EV_SCALE_MAX,
            "eps_abs_err_max": HYDRO_EPS_ABS_ERR_MAX,
            "primary_delta_ratio": HYDRO_PRIMARY_DELTA_RATIO,
            "lia_r0_convention": LIA_R0_CONVENTION,
            "independent_of_eq_multiplier": True,
        },
        "cs_definition": "dimensionless |lambda_rel * g_hat| / (1 + |lambda_rel|)",
        "redistribution": "constraint-aware QP, trust region, max relative length increase, nonlinear re-evaluation, rollback; writhe is not isotopy",
        "budgets": {"geometry_s": 6 * 3600, "hydro_s": 2 * 3600, "max_full_polish": 2, "max_n600": 1},
    }
    jdump(OUT / "ACCEPTANCE_CRITERIA.json", acceptance)
    docs = OUT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "METHOD.md").write_text(
        "\n".join([
            "# Ruban R0154 research v0.3.3",
            "",
            "MinRad uses ruban_research_v033.minrad. A cusp has radius 0. A straight vertex has infinite radius.",
            "Strut gradients come from the v0.3.0 fractional kernel. Kink gradients come from v0.3.3.",
            "The contact activation tolerance is the frozen ladder entry. The tolerance with the smallest chi is not selected.",
            "Feasibility scaling uses the lower thickness bound. Fixed-radius stationarity and scale-invariant stationarity are separate.",
            "Hydrodynamics uses an analytic segment kernel on the stored vertices. It does not equidistribute and it does not wait for the EqMultiplier patch.",
            "The production ridgerunner executable is not overwritten. A patched copy, when built, lives under ruban_research_v033/native.",
            "",
        ]),
        encoding="utf-8",
    )


def _report() -> None:
    py = _python()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(APP07) + os.pathsep + env.get("PYTHONPATH", "")
    env["PATH"] = str(Path(py).parent) + os.pathsep + env.get("PATH", "")
    out = OUT / "report_app07"
    if out.exists():
        shutil.rmtree(out)
    cmd = [py, "-m", "app07", "render", "--contract", str(REPORT_CONTRACT), "--out", str(out)]
    proc = subprocess.run([*cmd, "--engine", "pdflatex"], cwd=str(APP07), env=env)
    if proc.returncode != 0:
        if out.exists():
            shutil.rmtree(out)
        subprocess.run([*cmd, "--engine", "none"], cwd=str(APP07), env=env, check=False)
    bundle = out.parent / f"{out.name}_REPORT_ONLY.zip"
    dest = OUT.parent / "Ruban_R0154_Report_v033_REPORT_ONLY.zip"
    app_copy = APP07.parents[0] / "Ruban_R0154_Report_v033_REPORT_ONLY.zip"
    if bundle.is_file():
        shutil.copy2(bundle, dest)
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        Path(str(dest) + ".sha256").write_text(digest + "\n", encoding="utf-8")
        try:
            shutil.copy2(dest, app_copy)
            Path(str(app_copy) + ".sha256").write_text(digest + "\n", encoding="utf-8")
        except OSError:
            pass
        print(f"report zip {dest} {digest}", flush=True)
    pdf = out / "report.pdf"
    print(f"pdf={pdf if pdf.is_file() else 'NOT_PRODUCED'}", flush=True)


def main() -> int:
    py = _python()
    proc = subprocess.run([py, "-c", "import sys,numpy,scipy; print(sys.version); print(numpy.__version__, scipy.__version__)"])
    if proc.returncode != 0:
        raise SystemExit("Python 3.13 with numpy and scipy is required")
    scaffold()
    suite = unittest.defaultTestLoader.discover(str(ROOT / "ruban_research_v033" / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise SystemExit("unit tests failed")
    from ruban_research_v033.full_thickness import compile_native_tool
    from ruban_research_v033.records import jdump as dump

    native = compile_native_tool()
    dump(OUT / "audit" / "native_thickness_build.json", native)
    print(f"native thickness built={native.get('built')}", flush=True)
    from ruban_research_v033.run_hydro_fixed import main as hydro_main
    from ruban_research_v033.run_eqmult import main as eq_main
    from ruban_research_v033.run_joints import main as joints_main
    from ruban_research_v033.build_decision import main as decision_main
    from ruban_research_v033.build_outputs import main as outputs_main

    if hydro_main() != 0:
        raise SystemExit("hydro failed")
    if eq_main() != 0:
        raise SystemExit("eqmult failed")
    if joints_main() != 0:
        raise SystemExit("joints failed")
    if decision_main() != 0:
        raise SystemExit("decision failed")
    contract = subprocess.run([py, str(ROOT / "Outputs_Ruban" / "build_app07_report_contract_v033.py")], cwd=str(ROOT))
    if contract.returncode != 0:
        raise SystemExit(contract.returncode)
    _report()
    if outputs_main() != 0:
        raise SystemExit("zip failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
