"""Clean-room gate: unpack COMPLETE into a temp dir and run unittest without Workbench path."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from .constants import EXEC_EXECUTED, EXEC_FAILED, GATE_FAIL, GATE_PASS
from .paths import OUT
from .records import jdump


def main() -> int:
    parent = OUT.parent
    complete = parent / "Ruban_R0154_Ridgerunner_Research_v0.3.4_COMPLETE_inputs_settings_outputs.zip"
    if not complete.is_file():
        doc = {
            "execution_state": EXEC_FAILED,
            "scientific_status": GATE_FAIL,
            "reason": f"COMPLETE archive missing: {complete}",
        }
        jdump(OUT / "gates" / "cleanroom.json", doc)
        return 1

    with tempfile.TemporaryDirectory(prefix="ruban_v034_cleanroom_") as tmp:
        root = Path(tmp)
        with zipfile.ZipFile(complete, "r") as archive:
            archive.extractall(root)
        pkg = root / "ruban_research_v034"
        if not pkg.is_dir():
            doc = {
                "execution_state": EXEC_FAILED,
                "scientific_status": GATE_FAIL,
                "reason": "COMPLETE zip lacks ruban_research_v034/",
            }
            jdump(OUT / "gates" / "cleanroom.json", doc)
            return 1
        env = os.environ.copy()
        # Only the unpacked tree — no Workbench A002 on PYTHONPATH.
        env["PYTHONPATH"] = str(root)
        env.pop("PYTHONHOME", None)
        proc = subprocess.run(
            [
                env.get("PYTHON", r"C:\Program Files\Python313\python.exe"),
                "-m",
                "unittest",
                "ruban_research_v034.tests.test_v034_core",
                "-v",
            ],
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
        )
        doc = {
            "execution_state": EXEC_EXECUTED,
            "scientific_status": GATE_PASS if proc.returncode == 0 else GATE_FAIL,
            "returncode": proc.returncode,
            "stdout_tail": (proc.stdout or "")[-3000:],
            "stderr_tail": (proc.stderr or "")[-3000:],
            "pythonpath": env["PYTHONPATH"],
            "workbench_on_path": False,
            "reason": None if proc.returncode == 0 else "clean-room unittest failed",
        }
        jdump(OUT / "gates" / "cleanroom.json", doc)
        print(doc["scientific_status"], flush=True)
        return 0 if proc.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
