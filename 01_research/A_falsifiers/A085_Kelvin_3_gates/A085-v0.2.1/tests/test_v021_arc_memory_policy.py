"""N=256 and XPU-only heuristic warning contract: no actual Arc simulation claimed."""
from __future__ import annotations
import importlib, sys, types, subprocess
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kelvin3g.real_run import arc_memory_advisory, verified_arc_device
from tools.workbench_pipeline import main


def test_256_estimated_vram_exceeds_16gb_but_is_warning_only():
    d=arc_memory_advisory(256,12.0,installed_gib=16.0)
    assert d['grid']==256
    assert d['estimated_peak_gib']>16
    assert d['estimate_exceeds_soft_reference'] is True
    assert d['policy']=='WARNING_ONLY_NO_ESTIMATED_VRAM_BLOCK'
    assert d['feasibility']=='UNKNOWN_UNTIL_REAL_XPU_ALLOCATION'


def test_heuristic_does_not_raise_for_extreme_estimate():
    assert arc_memory_advisory(256,0.1,installed_gib=1.)['estimate_exceeds_soft_reference']
    assert arc_memory_advisory(256,100.,installed_gib=None)['estimate_exceeds_soft_reference'] is False


@pytest.mark.parametrize('grid',[15,17,0,-2])
def test_bad_grid_still_rejected(grid):
    with pytest.raises(ValueError,match='INVALID_ARC_MEMORY_ADVISORY_INPUT'):
        arc_memory_advisory(grid,12.)


def test_fake_intel_xpu_selects_xpu_not_cpu(monkeypatch):
    """Mocked *device detection* only; this cannot establish real GPU execution."""
    class Device:
        type='xpu'
        def __str__(self): return 'xpu:0'
    mocked=types.SimpleNamespace(
        __version__='FAKE_NOT_A_GPU_RUN',
        xpu=types.SimpleNamespace(is_available=lambda: True,
                                  get_device_properties=lambda index:types.SimpleNamespace(name='Intel Arc A770',total_memory=16*2**30)),
        device=lambda name:Device())
    monkeypatch.setitem(sys.modules,'torch',mocked)
    device,record=verified_arc_device(256,12.)
    assert device.type=='xpu'
    assert record['actual_arc_hardware_detected'] is True
    assert record['estimate_exceeds_soft_reference'] is True
    assert record['scientific_execution'] is False


def test_no_xpu_fails_no_cpu_fallback(monkeypatch):
    fake=types.SimpleNamespace(xpu=types.SimpleNamespace(is_available=lambda: False))
    monkeypatch.setitem(sys.modules,'torch',fake)
    with pytest.raises(RuntimeError,match='NO_CPU_FALLBACK'):
        verified_arc_device(256,12.)


def test_wrong_vendor_fails(monkeypatch):
    fake=types.SimpleNamespace(xpu=types.SimpleNamespace(is_available=lambda: True,
        get_device_properties=lambda index:types.SimpleNamespace(name='Another Vendor GPU',total_memory=16*2**30)))
    monkeypatch.setitem(sys.modules,'torch',fake)
    with pytest.raises(RuntimeError,match='WRONG_GPU_VENDOR'):
        verified_arc_device(256,12.)


def test_cli_256_no_allow_large_and_vram_is_warning_only(monkeypatch):
    captured=[]
    def call(cmd,cwd):
        captured.append(cmd)
        return types.SimpleNamespace(returncode=0)
    monkeypatch.setattr(subprocess,'run',call)
    rc=main(['RUN_ARC','--grid','256','--snapshots','3','--vram-limit-gib','12'])
    assert rc==0
    cmd=captured[0]
    assert cmd[cmd.index('--grid')+1]=='256'
    assert cmd[cmd.index('--vram-limit-gib')+1]=='12.0'
    assert '--allow-large' not in cmd
    assert cmd[cmd.index('--backend')+1]=='arc'


def test_upstream_source_pins_not_bundled_for_modification():
    assert not (ROOT/'resolver').exists()
    assert (ROOT/'reference_attestations'/'EULER_SOURCE_FILE_MANIFEST.json').is_file()
    assert (ROOT/'reference_attestations'/'FRAMEWORK_CANONICAL_FREEZE.json').is_file()


def test_gpu_plan_only_no_gpu_execution(capsys):
    rc=main(['GPU_PLAN','--grid','256','--installed-vram-gib','16'])
    assert rc==0
    assert 'WARNING_ONLY_NO_ESTIMATED_VRAM_BLOCK' in capsys.readouterr().out


def test_failed_gpu_run_writes_blocked_ledger(tmp_path,monkeypatch):
    from kelvin3g import real_run
    def raise_oom(_):raise MemoryError('XPU_REAL_OUT_OF_MEMORY')
    monkeypatch.setattr(real_run,'run',raise_oom)
    rc=real_run.main(['--backend','arc','--grid','256','--output-parent',str(tmp_path)])
    assert rc==3
    receipts=list(tmp_path.glob('A085-v0.2.1_arc_n256_*_BLOCKED.json'))
    assert len(receipts)==1
    import json
    data=json.loads(receipts[0].read_text())
    assert data['scientific_completion']=='NOT_ESTABLISHED'
    assert data['error_type']=='MemoryError'


def test_a085_bootstrap_accepts_existing_id_not_new_family(tmp_path,monkeypatch):
    from tools import bootstrap_framework_instance as b
    assert b.id_present_in_json.__name__=='id_present_in_json'
    data={'families':[{'id':'A085','versions':['v0.2.0']}]}
    reg=tmp_path/'family_hierarchy.json';reg.write_text(__import__('json').dumps(data))
    assert b.id_present_in_json(reg,'A085')
    assert not b.id_present_in_json(reg,'A086')
    txt=(ROOT/'tools/bootstrap_framework_instance.py').read_text()
    assert "f'{args.catalog_id}-v0.2.1'" in txt
    assert 'A085_MISSING_FROM_CANONICAL_REGISTRY' in txt
