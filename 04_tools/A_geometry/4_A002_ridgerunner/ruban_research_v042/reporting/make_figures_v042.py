"""Figures spanning B0∈[0,1] from measured scan products."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from ruban_research_v042.paths import OUTPUTS, ensure_out_dirs


def _load(rel: str):
    p = OUTPUTS / rel
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def run() -> list[str]:
    ensure_out_dirs()
    figdir = OUTPUTS / "figures"
    figdir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    ext = _load("scans/extended_B0_scan.json")
    bound = _load("scans/analytical_thickness_bound_validation.json")
    if not ext:
        return written

    def rows_eps(scan_key: str):
        block = ext.get(scan_key) or {}
        rows = [r for r in block.get("rows", []) if "epsilon" in r]
        xs = [r["B0"] for r in rows]
        ys = [r["epsilon"] for r in rows]
        return xs, ys

    # 1. residual curves
    fig, ax = plt.subplots()
    for key, lab in (("S1", "S1"), ("S3B", "S3B")):
        xs, ys = rows_eps(key)
        if xs:
            ax.plot(xs, ys, "o-", label=lab, markersize=3)
    ax.set_xlabel("B0")
    ax.set_ylabel(r"$\epsilon_\perp$")
    ax.set_title("Extended B0 residual curves")
    ax.legend()
    ax.grid(True, alpha=0.3)
    p = figdir / "fig_v042_01_residual_curves.png"
    fig.savefig(p, dpi=140, bbox_inches="tight")
    plt.close(fig)
    written.append(str(p))

    # 2. Thi vs bound
    if bound and bound.get("rows"):
        fig, ax = plt.subplots()
        xs = [r["B0"] for r in bound["rows"]]
        ax.plot(xs, [r.get("Thi_p") for r in bound["rows"]], "o-", label="Thi_p")
        ax.plot(xs, [r.get("bound") for r in bound["rows"]], "s--", label="analytical upper bound")
        ax.set_xlabel("B0")
        ax.set_ylabel("thickness")
        ax.legend()
        ax.grid(True, alpha=0.3)
        p = figdir / "fig_v042_02_thi_vs_bound.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

    # 3. feasible intervals
    s3rows = (ext.get("S3B") or {}).get("rows") or []
    if s3rows:
        fig, ax = plt.subplots()
        for r in s3rows:
            c = "tab:green" if r.get("feasible") else ("tab:orange" if r.get("eligible_S3B") else "tab:red")
            ax.scatter([r["B0"]], [1.0 if r.get("feasible") else 0.0], c=c, s=20)
        ax.set_xlabel("B0")
        ax.set_ylabel("feasible")
        ax.set_title("S3B feasible / ineligible diagnostic")
        p = figdir / "fig_v042_03_feasible_intervals.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

    # 4. delta/Thi
    fig, ax = plt.subplots()
    xs, _ = rows_eps("S1")
    dthi = [r.get("delta_over_Thi") for r in (ext.get("S1") or {}).get("rows", []) if "epsilon" in r]
    if xs and any(v is not None for v in dthi):
        ax.plot(xs, dthi, "o-")
        ax.set_xlabel("B0")
        ax.set_ylabel("delta/Thi")
        p = figdir / "fig_v042_04_delta_over_thi.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

    # 5. abs RMS
    fig, ax = plt.subplots()
    for key, lab in (("S1", "S1"), ("S3B", "S3B")):
        rows = [r for r in (ext.get(key) or {}).get("rows", []) if "abs_rms" in r]
        if rows:
            ax.plot([r["B0"] for r in rows], [r["abs_rms"] for r in rows], "o-", label=lab, markersize=3)
    ax.set_xlabel("B0")
    ax.set_ylabel("abs normal RMS")
    ax.legend()
    p = figdir / "fig_v042_05_abs_rms.png"
    fig.savefig(p, dpi=140, bbox_inches="tight")
    plt.close(fig)
    written.append(str(p))

    # 6–7 energy / generators if present
    rows = [r for r in (ext.get("S1") or {}).get("rows", []) if "H_delta" in r]
    if rows:
        fig, ax = plt.subplots()
        ax.plot([r["B0"] for r in rows], [r["H_delta"] for r in rows], "o-")
        ax.set_xlabel("B0")
        ax.set_ylabel("H_delta")
        p = figdir / "fig_v042_06_hamiltonian_energy.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

    rows = [r for r in (ext.get("S1") or {}).get("rows", []) if "U" in r]
    if rows:
        fig, ax = plt.subplots()
        Uz = [np.linalg.norm(r["U"]) for r in rows]
        Oz = [np.linalg.norm(r["Omega"]) for r in rows]
        ax.plot([r["B0"] for r in rows], Uz, "o-", label="|U|")
        ax.plot([r["B0"] for r in rows], Oz, "s-", label="|Omega|")
        ax.legend()
        ax.set_xlabel("B0")
        p = figdir / "fig_v042_07_rigid_motion_generators.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

    # 8. degeneration overlay schematic (analytic samples)
    from ruban_research_v042.geometry.loaders import sample_polygon

    fig = plt.figure()
    ax = fig.add_subplot(111, projection="3d")
    for b0, col in ((0.02, "C0"), (0.154, "C1"), (0.85, "C2"), (0.99, "C3")):
        pts = sample_polygon(128, R0=1.0, r0=b0)
        ax.plot(pts[:, 0], pts[:, 1], pts[:, 2], color=col, label=f"B0={b0}", linewidth=1)
    ax.legend(fontsize=7)
    ax.set_title("Geometry overlays near degeneration limits")
    p = figdir / "fig_v042_08_degeneration_overlays.png"
    fig.savefig(p, dpi=140, bbox_inches="tight")
    plt.close(fig)
    written.append(str(p))

    dump = {"figures": written}
    (figdir / "figure_index_v042.json").write_text(json.dumps(dump, indent=2), encoding="utf-8")
    return written


if __name__ == "__main__":
    print(len(run()))
