"""Pinned environment / dependency probe. Does not claim fully offline reproducibility."""

from __future__ import annotations

import json
import sys
from importlib import import_module
from pathlib import Path

from ruban_research_v035.hashutil import dump_json
from ruban_research_v035.paths import APP07, MANIFESTS, PYTHON, ensure_out_dirs


def main() -> int:
    ensure_out_dirs()
    mods = {}
    for name in ("numpy", "scipy", "matplotlib"):
        try:
            m = import_module(name)
            mods[name] = {"ok": True, "version": getattr(m, "__version__", None)}
        except Exception as exc:  # noqa: BLE001
            mods[name] = {"ok": False, "error": str(exc)}
    doc = {
        "python": sys.version,
        "executable": sys.executable,
        "configured_PYTHON": str(PYTHON),
        "modules": mods,
        "app07_present": APP07.is_dir(),
        "app07_path": str(APP07),
        "reproducibility_class": {
            "project_self_contained": "partial_during_development",
            "dependency_self_contained": False,
            "fully_offline_reproducible": False,
            "note": "Python/SciPy/MiKTeX require external install unless vendored.",
        },
    }
    dump_json(MANIFESTS / "environment_manifest.json", doc)
    print(json.dumps(doc, indent=2))
    return 0 if all(v.get("ok") for v in mods.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
