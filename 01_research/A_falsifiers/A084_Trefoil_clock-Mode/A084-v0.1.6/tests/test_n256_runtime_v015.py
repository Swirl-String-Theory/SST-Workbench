"""Explicit N256 runtime allocation policy; no N256 science executed by tests."""
import json
from pathlib import Path
import pytest
from trefoil_clock.native_dd32_bridge import ROOT,validate,run,check_pins
from scripts.g3_material_tracker import run as run_material

def native():return json.loads((ROOT/'configs/native_n256_runtime_probe.json').read_text())

def test_runtime_policy_passes_estimate_gate_only():
    cfg=native();d=validate(cfg)
    assert d['N']==256 and d['estimated_cap_exceeded']
    assert d['memory_screen']=='DEFER_TO_ACTUAL_ALLOCATION'
    assert d['gpu_memory_policy']=='runtime_allocation'
    assert d['qualification_resolution_screen']

def test_default_policy_still_blocks_estimate():
    cfg=native();cfg.pop('gpu_memory_policy')
    assert validate(cfg)['memory_screen']=='BLOCKED_ESTIMATED_VRAM'

def test_no_fake_execution_or_fallback_on_missing_binary(tmp_path):
    cfg=native()
    with pytest.raises(RuntimeError,match='NATIVE_BINARY_NOT_BUILT'):
        run(cfg,'intel-dd32',output=tmp_path/'no-run',binary=tmp_path/'absent.exe')
    assert not (tmp_path/'no-run').exists()

def test_explicit_runtime_policy_preflight_science_false():
    p=run(native(),'intel-dd32',preflight_only=True)
    assert not p['science_executed']
    assert p['screen']['memory_screen']=='DEFER_TO_ACTUAL_ALLOCATION'

def test_invalid_memory_policy_rejected():
    cfg=native();cfg['gpu_memory_policy']='disable_all_checks'
    with pytest.raises(ValueError,match='gpu_memory_policy'):validate(cfg)

def test_material_n256_runtime_policy_declared_and_no_fake_run():
    cfg=json.loads((ROOT/'configs/g3_material_cpu_n256_runtime_probe.json').read_text())
    assert cfg['N']==256 and cfg['ram_memory_policy']=='runtime_allocation'
    assert cfg['steps']==1

def test_cpu_material_runtime_override_evaluated_on_small_grid(tmp_path):
    cfg=json.loads((ROOT/'configs/g3_material_cpu_n256_runtime_probe.json').read_text())
    cfg.update(N=8,steps=1,tracer_points=24,ring_points=4)
    result=run_material(cfg,tmp_path/'cpu-test')
    assert result['memory_plan']['ram_memory_policy']=='runtime_allocation'
    assert not result['memory_plan']['preflight_block_enabled']
    assert result['G3']['status']=='UNRESOLVED'

def test_old_cpu_memory_preflight_still_blocks_when_requested(tmp_path):
    cfg=json.loads((ROOT/'configs/g3_material_cpu_n256_runtime_probe.json').read_text())
    cfg.update(N=8,steps=1,tracer_points=24,ring_points=4,ram_memory_policy='estimated_preflight',ram_cap_gib=1e-10)
    with pytest.raises(MemoryError,match='estimated CPU'):run_material(cfg,tmp_path/'not-made')
