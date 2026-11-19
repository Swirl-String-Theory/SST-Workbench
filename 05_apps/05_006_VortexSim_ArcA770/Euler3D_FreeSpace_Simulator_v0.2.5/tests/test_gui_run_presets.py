"""Pure GUI preset checks; no UI window or Euler simulation needed."""
from dataclasses import replace
import pytest
from free_euler.gui_run_presets import RUN_PROFILES, profile_candidate, format_profile_fields
from free_euler.gui_runtime import PRESETS, RunConfig,load_preset,grid_geometry_guard


def test_custom_profile_is_noop():
    cfg=RunConfig(grid=64,backend='xpu')
    assert profile_candidate(cfg,'Manual / unchanged') is cfg


@pytest.mark.parametrize('grid', [48,64,80,96])
def test_grid_profile_changes_only_explicit_physics_fields(grid):
    cfg=RunConfig(preset=PRESETS[1],backend='xpu',grid=24,box=6,sigma=.5,
                  circulation=2,density=3,dt_cap=.001,final_time=.02)
    new=profile_candidate(cfg,f"{'Smoke' if grid==48 else 'Grid'} | {grid}³ | t=.006")
    assert new.grid==grid
    assert new.backend==cfg.backend and new.preset==cfg.preset
    assert cfg.grid==24 and cfg.sigma==.5  # immutable original
    assert new.sigma==.4 and new.box==6 and new.dt_cap==.0005
    assert new.circulation==1 and new.density==1
    grid_geometry_guard(load_preset(new.preset),new)


def test_dynamics_profile_has_fixed_time_and_is_not_certification():
    new=profile_candidate(RunConfig(), 'Dynamics | 96³ | t=.030')
    assert new.final_time==.030 and new.dt_cap==.0005
    assert new.grid==96
    assert new.max_steps>=60  # final-time runs must not stop at the previous 100-step default


def test_profile_formatting_round_trips():
    cfg=profile_candidate(RunConfig(), 'Grid | 80³ | t=.006')
    data=format_profile_fields(cfg)
    assert int(data['grid'])==cfg.grid
    assert float(data['sigma'])==cfg.sigma
    assert float(data['dt'])==cfg.dt_cap
    assert float(data['tend'])==cfg.final_time


def test_profile_rejects_unknown():
    with pytest.raises(ValueError,match='Unknown run preset'):
        profile_candidate(RunConfig(),'not a profile')
