"""Unit tests for P0 experiment-contract auditor."""

from __future__ import annotations

from ruban_research_v042.contracts.auditor import (
    _base_valid_record,
    audit_experiment_record,
    run_negative_controls,
)


def test_valid_record_passes():
    r = _base_valid_record()
    out = audit_experiment_record(r, manifest={"manifest_hash": None})
    assert out["status"] == "PASS", out


def test_lbfgs_rejected():
    r = _base_valid_record()
    r["solver"] = "L-BFGS-B"
    out = audit_experiment_record(r, manifest={"manifest_hash": None})
    assert out["status"] == "FAIL"
    assert any("forbidden" in x or "trust" in x for x in out["reasons"])


def test_proxy_thickness_rejected():
    r = _base_valid_record()
    r["Thi_source"] = "polygonal_thickness_proxy"
    out = audit_experiment_record(r, manifest={"manifest_hash": None})
    assert out["status"] == "FAIL"


def test_threshold_loosened_rejected():
    r = _base_valid_record()
    r["eps_threshold"] = 1e-2
    out = audit_experiment_record(r, manifest={"manifest_hash": None})
    assert out["status"] == "FAIL"


def test_negative_controls_suite():
    out = run_negative_controls()
    assert out["overall"] == "PASS"
    assert out["n_negative"] >= 10
