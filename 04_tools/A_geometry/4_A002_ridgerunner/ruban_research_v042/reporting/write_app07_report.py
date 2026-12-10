"""App07 RENDER_ONLY report packaging (no science promotion)."""

from __future__ import annotations

import json
from pathlib import Path

from ruban_research_v042.hashutil import dump_json, sha256_file
from ruban_research_v042.paths import OUT, OUTPUTS, ensure_out_dirs


def run() -> dict:
    ensure_out_dirs()
    docs = OUT / "docs"
    docs.mkdir(parents=True, exist_ok=True)

    decision = json.loads((OUTPUTS / "gates" / "research_decision.json").read_text(encoding="utf-8"))
    # Minimal printable report via matplotlib PdfPages
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib.backends.backend_pdf import PdfPages
    import matplotlib.pyplot as plt

    pdf_path = OUTPUTS / "figures" / "App07_Ruban_v042_RENDER_ONLY.pdf"
    with PdfPages(pdf_path) as pdf:
        fig = plt.figure(figsize=(8.5, 11))
        fig.text(0.1, 0.9, "Ruban R0154 Research v0.4.2", fontsize=16, weight="bold")
        fig.text(0.1, 0.86, "App07 RENDER_ONLY_NO_SCIENCE_PROMOTION", fontsize=11)
        fig.text(0.1, 0.82, "A088-v0.4.2 / ruban_research_v042", fontsize=10)
        lines = [
            f"Gates PASS={decision.get('n_pass')} FAIL={decision.get('n_fail')} BLOCKED={decision.get('n_blocked')}",
            "",
            "Hypotheses:",
        ]
        for k, v in (decision.get("hypotheses") or {}).items():
            lines.append(f"  {k}: {v}")
        lines += [
            "",
            "Mandatory notes:",
            "  - Vertex thickness proxy banned from feasibility",
            "  - RE solver: trust-constr (L-BFGS substitution rejected by P0)",
            "  - RE06: nabla K root solve (not velocity residual LS)",
            "  - Extended B0 domain to ~1; B0=1 singular negative control only",
            "  - GPU/Euler BLOCKED; no Electron Closure claims",
            "",
            decision.get("summary", ""),
        ]
        fig.text(0.1, 0.78, "\n".join(lines), fontsize=8, family="monospace", va="top")
        pdf.savefig(fig)
        plt.close(fig)

        # Attach key figures if present
        for figpath in sorted((OUTPUTS / "figures").glob("fig_v042_*.png")):
            img = plt.imread(figpath)
            f = plt.figure(figsize=(8.5, 11))
            ax = f.add_subplot(111)
            ax.imshow(img)
            ax.axis("off")
            ax.set_title(figpath.name, fontsize=9)
            pdf.savefig(f)
            plt.close(f)

    contract = {
        "mode": "RENDER_ONLY_NO_SCIENCE_PROMOTION",
        "pdf": str(pdf_path),
        "sha256": sha256_file(pdf_path),
        "gates_source": "outputs/gates/research_decision.json",
        "science_promotion": False,
    }
    dump_json(OUT / "reporting" / "contracts" / "app07_report_contract.json", contract)
    dump_json(docs / "APP07_RENDER_ONLY.json", contract)
    (docs / "DECISION.md").write_text(
        "# v0.4.2 Decision\n\n"
        + decision.get("summary", "")
        + "\n\n"
        + "\n".join(f"- {k}: {v}" for k, v in decision.get("hypotheses", {}).items())
        + "\n",
        encoding="utf-8",
    )
    return contract


if __name__ == "__main__":
    print(run())
