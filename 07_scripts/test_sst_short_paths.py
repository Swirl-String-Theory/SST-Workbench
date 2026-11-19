"""Tests for 07_scripts/sst_short_paths.py."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

WB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WB / "07_scripts"))

import junctions as jn  # noqa: E402
import sst_short_paths as sp  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt", reason="junctions need Windows")


REQUIRED_KEYS = {
    "falsifiers": "01_research/A_falsifiers",
    "pipelines": "01_research/E_pipelines",
    "knotlibs": "02_libraries/A_knot_libraries",
    "apps": "05_apps",
    "frameworks": "06_templates/SST_Falsifier_Framework",
    "euler": "04_tools/A_geometry/4_A004_EulerGenerator",
    "root": "",
}


def _init_scratch(tmp_path: Path) -> tuple[Path, Path]:
    """Minimal workbench + short-root with mapped target dirs."""
    wb = tmp_path / "workbench"
    short = tmp_path / "SST"
    wb.mkdir(parents=True, exist_ok=True)
    (wb / ".sst-workbench-root").write_text("catalog_schema: 1\n", encoding="utf-8")
    for rel in sp.SHORT_PATH_MAP.values():
        target = sp.resolve_target(wb, rel)
        target.mkdir(parents=True, exist_ok=True)
        marker = target / f"_marker_{target.name or 'root'}.txt"
        if not marker.exists():
            marker.write_text("ok\n", encoding="utf-8")
    return wb, short


def test_mapping_covers_plan_shortcuts():
    for key, rel in REQUIRED_KEYS.items():
        assert key in sp.SHORT_PATH_MAP
        assert sp.SHORT_PATH_MAP[key] == rel


def test_mapping_has_no_version_leaf_paths():
    for name, rel in sp.SHORT_PATH_MAP.items():
        parts = [p for p in rel.replace("\\", "/").split("/") if p]
        assert not any(p.startswith("v") and p[1:2].isdigit() for p in parts), (
            f"{name} points at version path: {rel}"
        )
        assert "-v" not in rel.lower(), f"{name} looks versioned: {rel}"


def test_create_verify_remove_roundtrip(tmp_path: Path):
    wb, short = _init_scratch(tmp_path)
    assert sp.cmd_create(wb, short) == 0
    assert sp.cmd_verify(wb, short) == 0

    for name, rel in sp.SHORT_PATH_MAP.items():
        link = short / name
        expected = sp.resolve_target(wb, rel)
        assert jn.is_junction(link)
        assert jn.junction_target(link) == expected
        # Target content reachable through the junction.
        markers = list(expected.glob("_marker_*.txt"))
        assert markers
        via_link = link / markers[0].name
        assert via_link.is_file()
        assert via_link.read_text(encoding="utf-8") == "ok\n"

    assert sp.cmd_remove(wb, short) == 0
    for name in sp.SHORT_PATH_MAP:
        assert not (short / name).exists()

    # Targets untouched after remove.
    for rel in sp.SHORT_PATH_MAP.values():
        target = sp.resolve_target(wb, rel)
        assert target.is_dir()
        assert any(target.glob("_marker_*.txt"))


def test_create_idempotent(tmp_path: Path):
    wb, short = _init_scratch(tmp_path)
    assert sp.cmd_create(wb, short) == 0
    assert sp.cmd_create(wb, short) == 0
    assert sp.cmd_verify(wb, short) == 0


def test_create_refuses_wrong_existing_junction(tmp_path: Path):
    wb, short = _init_scratch(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    short.mkdir(parents=True)
    jn.create_junction(short / "falsifiers", other)
    rc = sp.cmd_create(wb, short)
    assert rc != 0


def test_verify_fails_when_missing(tmp_path: Path):
    wb, short = _init_scratch(tmp_path)
    assert sp.cmd_verify(wb, short) != 0


def test_cli_create_verify_with_overrides(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    wb, short = _init_scratch(tmp_path)
    monkeypatch.delenv("SST_SHORT_ROOT", raising=False)
    monkeypatch.delenv("SST_WORKBENCH_ROOT", raising=False)
    rc = sp.main(
        [
            "--root",
            str(wb),
            "--short-root",
            str(short),
            "create",
        ]
    )
    assert rc == 0
    rc = sp.main(
        [
            "--root",
            str(wb),
            "--short-root",
            str(short),
            "verify",
        ]
    )
    assert rc == 0


def test_status_runs(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    wb, short = _init_scratch(tmp_path)
    assert sp.cmd_status(wb, short) == 0
    out = capsys.readouterr().out
    assert "falsifiers" in out
    assert "MISSING" in out
