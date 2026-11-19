"""Adversarial numerical input-guard tests (NOT physics certification)."""
from dataclasses import replace
import pytest

from free_euler.gui_runtime import RunConfig, PRESETS, load_preset, grid_geometry_guard
from free_euler.gui_repair import (diagnose, suggest_repairs, preferred_autofix,
                                    with_repair_provenance)


def _case(**kwargs):
    cfg=replace(RunConfig(preset=PRESETS[0]),**kwargs)
    return cfg,load_preset(cfg.preset)


def _all_pass(cfg,comp):
    for choice in suggest_repairs(cfg,comp):
        choice.config.validate()
        grid_geometry_guard(comp,choice.config)
        assert choice.config.grid%2==0
        assert choice.config.grid<=256
        assert choice.sigma_over_h>=1.5
        assert choice.margin_over_sigma>=4-1e-12


def test_original_ruban_gui_defaults_pass():
    cfg=RunConfig()
    comp=load_preset(cfg.preset)
    assert diagnose(comp,cfg)['codes']==[]
    assert suggest_repairs(cfg,comp)==[]


def test_reproduces_exact_screenshot_sigma_over_h_1_12():
    cfg,comp=_case(grid=24,box=6.,sigma=.28)
    diag=diagnose(comp,cfg)
    assert diag['sigma_over_h']==pytest.approx(1.12)
    opts=suggest_repairs(cfg,comp)
    assert {o.key for o in opts}>={'N_ONLY','SIGMA_ONLY'}
    n=next(o for o in opts if o.key=='N_ONLY')
    assert n.config.grid==34
    assert n.config.sigma==cfg.sigma
    assert n.config.box==cfg.box
    _all_pass(cfg,comp)


def test_all_suggestions_satisfy_both_guards_for_core():
    cfg,comp=_case(grid=24,box=6.,sigma=.25)
    _all_pass(cfg,comp)
    assert preferred_autofix(suggest_repairs(cfg,comp)).key=='N_ONLY'


def test_boundary_and_grid_can_require_joint_changes():
    cfg,comp=_case(grid=16,box=4.,sigma=.6)
    assert 'BOUNDARY_INITIALIZATION_RISK' in diagnose(comp,cfg)['codes']
    opts=suggest_repairs(cfg,comp)
    assert any(o.key in ('BOX_AND_N','SIGMA_AND_N') for o in opts)
    _all_pass(cfg,comp)
    assert preferred_autofix(opts) is None


def test_expanding_box_is_not_falsely_offered_as_core_fix():
    cfg,comp=_case(grid=24,box=6.,sigma=.25)
    assert 'CORE_UNDERRESOLVED' in diagnose(comp,cfg)['codes']
    assert 'BOX_EXPAND' not in {o.key for o in suggest_repairs(cfg,comp)}


def test_large_grid_memory_automatic_repair_refused_but_manual_allowed():
    cfg,comp=_case(grid=16,box=6.,sigma=.15)
    opts=suggest_repairs(cfg,comp)
    large=next(o for o in opts if o.key=='N_ONLY')
    assert large.grid_memory_factor>4
    assert preferred_autofix(opts) is None


def test_no_unattended_sigma_or_box_modification():
    cfg,comp=_case(grid=16,box=30.,sigma=.05)
    opts=suggest_repairs(cfg,comp)
    assert any(o.key=='SIGMA_ONLY' for o in opts)
    assert preferred_autofix(opts) is None
    _all_pass(cfg,comp)


def test_provenance_records_before_after_and_scientific_limit():
    cfg,comp=_case(grid=24,box=6.,sigma=.28)
    option=next(o for o in suggest_repairs(cfg,comp) if o.key=='N_ONLY')
    repaired=with_repair_provenance(cfg,option,'MANUAL_SUGGESTION')
    assert cfg.repair_record is None
    assert repaired.grid==34
    assert repaired.repair_record['original_config']['grid']==24
    assert repaired.repair_record['effective_config']['grid']==34
    assert repaired.repair_record['physical_inputs_changed'] is False
    assert 'NOT Euler physical certification' in repaired.repair_record['note']


def test_sigma_change_flagged_physical():
    cfg,comp=_case(grid=24,box=6.,sigma=.28)
    option=next(o for o in suggest_repairs(cfg,comp) if o.key=='SIGMA_ONLY')
    updated=with_repair_provenance(cfg,option,'MANUAL_SUGGESTION')
    assert updated.repair_record['physical_inputs_changed'] is True
    assert updated.sigma>cfg.sigma


def test_no_proposals_if_good_input():
    cfg,comp=_case(grid=48,box=6.,sigma=.4)
    assert suggest_repairs(cfg,comp)==[]


def test_over_resolution_cap_no_silent_grid_override():
    cfg,comp=_case(grid=16,box=30.,sigma=.005)
    assert not any(o.key=='N_ONLY' for o in suggest_repairs(cfg,comp))


def test_all_suggestions_for_varied_cases_admissible():
    for spec in [dict(grid=24,box=6,sigma=.3),dict(grid=16,box=4,sigma=.6),
                 dict(grid=32,box=4,sigma=.4),dict(grid=16,box=30,sigma=.05),
                 dict(grid=24,box=6,sigma=.28)]:
        cfg,comp=_case(**spec)
        _all_pass(cfg,comp)
