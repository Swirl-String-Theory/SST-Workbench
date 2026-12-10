"""Generate measured-data figures (no fictional curves)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from ruban_research_v040.paths import OUTPUTS, ensure_out_dirs


def _load(name: str):
    p = OUTPUTS / "independent_audit" / name
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def run() -> list[str]:
    ensure_out_dirs()
    figdir = OUTPUTS / "figures"
    figdir.mkdir(parents=True, exist_ok=True)
    written = []

    audit = _load("external_audit_reproduction.json")
    reg = _load("regularisation_sensitivity.json")
    scan = json.loads((OUTPUTS / "equilibrium" / "analytical_family_scan.json").read_text(encoding="utf-8")) if (OUTPUTS / "equilibrium" / "analytical_family_scan.json").is_file() else None

    if audit:
        # Evaluation ladder Protocol C
        rows = audit["protocol_C_eta0p05"]["rows"]
        Ms = [r["M"] for r in rows]
        er = [r["ruban"]["epsilon"] for r in rows]
        et = [r["t05"]["epsilon"] for r in rows]
        fig, ax = plt.subplots()
        ax.plot(Ms, er, "o-", label="R512")
        ax.plot(Ms, et, "s-", label="T300")
        ax.set_xscale("log", base=2)
        ax.set_xlabel("M (eval points per edge)")
        ax.set_ylabel(r"$\epsilon_\perp$")
        ax.set_title("Protocol C δ/Thi=0.05 evaluation ladder")
        ax.legend()
        ax.grid(True, alpha=0.3)
        p = figdir / "fig03_eval_ladder_protocol_C.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

        # Matched length
        rowsb = audit["protocol_B_eta0p05"]["rows"]
        fig, ax = plt.subplots()
        ax.plot([r["M"] for r in rowsb], [r["ruban"]["epsilon"] for r in rowsb], "o-", label="R512")
        ax.plot([r["M"] for r in rowsb], [r["t05"]["epsilon"] for r in rowsb], "s-", label="T300")
        ax.set_xscale("log", base=2)
        ax.set_xlabel("M")
        ax.set_ylabel(r"$\epsilon_\perp$")
        ax.set_title("Protocol B matched-length δ/L=0.05")
        ax.legend()
        p = figdir / "fig04_matched_length_residual.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

        fig, ax = plt.subplots()
        ax.plot(Ms, er, "o-", label="R512")
        ax.plot(Ms, et, "s-", label="T300")
        ax.set_xscale("log", base=2)
        ax.set_xlabel("M")
        ax.set_ylabel(r"$\epsilon_\perp$")
        ax.set_title("Protocol C matched-thickness δ/Thi=0.05")
        ax.legend()
        p = figdir / "fig05_matched_thickness_residual.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

    if reg:
        summary = reg["summary"]
        fig, ax = plt.subplots()
        for mode, marker in [("B", "o"), ("C", "s")]:
            rows = [s for s in summary if s["mode"] == mode]
            ax.plot([s["eta"] for s in rows], [s["R_eps"] for s in rows], marker + "-", label=f"Protocol {mode}")
        ax.axhline(1.0, color="k", ls="--", lw=0.8)
        ax.set_xlabel(r"$\eta$")
        ax.set_ylabel(r"$\mathcal{R}_\epsilon$ = eps_T05 / eps_Ruban")
        ax.set_title("Regularisation sensitivity of rank order")
        ax.legend()
        p = figdir / "fig06_regularisation_sensitivity.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

        # Relative vs absolute
        fig, ax = plt.subplots()
        for s in summary:
            ax.scatter(s["eps_ruban"], s["abs_rms_ruban"], c="C0", marker="o")
            ax.scatter(s["eps_t05"], s["abs_rms_t05"], c="C1", marker="s")
        ax.set_xlabel(r"$\epsilon_\perp$")
        ax.set_ylabel("absolute normal RMS")
        ax.set_title("Relative vs absolute normal residual")
        p = figdir / "fig07_rel_vs_abs_residual.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

    if scan:
        rows = scan["rows"]
        fig, ax = plt.subplots()
        ax.plot([r["B0"] for r in rows], [r["epsilon"] for r in rows], "o-")
        ax.axvline(0.154, color="r", ls="--", label="historical R0154")
        ax.set_xlabel("B0")
        ax.set_ylabel(r"$\epsilon_\perp$")
        ax.set_title("Analytical Ruban family scan")
        ax.legend()
        p = figdir / "fig14_B0_vs_residual.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

    # Gate matrix heatmap-like table figure
    gates_path = OUTPUTS / "gates" / "gate_registry.json"
    if gates_path.is_file():
        gates = json.loads(gates_path.read_text(encoding="utf-8"))["gates"]
        labels = [g["gate_id"] for g in gates]
        status_map = {"PASS": 2, "UNRESOLVED": 1, "FAIL": 0, "BLOCKED": -1}
        vals = [status_map.get(g["scientific_status"], -2) for g in gates]
        fig, ax = plt.subplots(figsize=(10, 2.5))
        ax.imshow(np.array(vals)[None, :], aspect="auto", cmap="RdYlGn", vmin=-1, vmax=2)
        ax.set_yticks([])
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=90, fontsize=7)
        ax.set_title("Gate scientific status (executed subset)")
        p = figdir / "fig24_gate_matrix.png"
        fig.savefig(p, dpi=140, bbox_inches="tight")
        plt.close(fig)
        written.append(str(p))

    return written


def main() -> None:
    w = run()
    print("figures", len(w))
    for p in w:
        print(p)


if __name__ == "__main__":
    main()
