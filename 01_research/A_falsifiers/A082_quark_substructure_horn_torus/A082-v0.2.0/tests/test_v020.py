from pathlib import Path
import json
import sys
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.coupling import passive_shear_continuity,source_nonidentifiability
from core.euler_campaign import _geometry,_nonrigid_displacement,estimated_memory_gib,n_required,evaluate_ladder,run_case
from core.gpu_euler import detect_device
from sst_falsifier.gates import load_gate_plan,GateLedger
ROOT=Path(__file__).resolve().parents[1]

def test_exact_current_continuity():
    z=passive_shear_continuity(n=96)
    assert z['dimensionless_max_residual']<1e-13
    assert z['relative_total_charge_deviation']<1e-13
    assert not z['derived_from_euler_vorticity']

def test_continuity_si_scales():
    a=passive_shear_continuity(speed_m_s=2e6)
    b=passive_shear_continuity(speed_m_s=1e6)
    assert abs(a['time_s']/b['time_s']-.5)<1e-13

def test_mixture_not_identifiable():
    m=source_nonidentifiability()
    assert m['rows'][0]['F_real'][-1]>.99
    assert m['rows'][-1]['F_real'][-1]<1e-100
    assert m['authority'].startswith('ARBITRARY')

def test_core_resolution_requirement():
    assert n_required(core=.154,box=10,effective_points=4)==390
    assert estimated_memory_gib(390)>64

def test_geometry_invariant_under_translation():
    t=np.linspace(0,2*np.pi,128,endpoint=False)
    x=np.column_stack((np.cos(t),np.sin(t),np.sin(3*t)))
    a=_geometry(x,.154);b=_geometry(x+[1,2,-5],.154)
    assert abs(a['length_code']-b['length_code'])<1e-12
    assert _nonrigid_displacement(x,x+[1,2,-5])<1e-12

def test_rigid_rotation_removed():
    t=np.linspace(0,2*np.pi,64,endpoint=False)
    x=np.column_stack((np.cos(t),np.sin(t),.2*np.sin(3*t)))
    Q=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
    assert _nonrigid_displacement(x,x@Q)<1e-12

def test_ladder_same_time_required():
    r={'marker_final_code':[[0.,0.,0.],[1.,0.,0.]], 't_final_code':.1,'small_radius_effective_points':1.}
    s={**r,'t_final_code':.2}
    assert evaluate_ladder([r,s,r],'temporal')['status']=='INVALID'

def test_ladder_always_diagnostic():
    a={'marker_final_code':[[0.,0.,0.],[1.,0.,0.]],'t_final_code':.1,'small_radius_effective_points':10.}
    b={**a,'marker_final_code':[[0.001,0.,0.],[1.001,0.,0.]]}
    c={**a,'marker_final_code':[[0.0012,0.,0.],[1.0012,0.,0.]]}
    r=evaluate_ladder([a,b,c],'spatial')
    assert r['status']=='DIAGNOSTIC_ONLY'
    assert r['exploratory_contract_met']

def test_pinned_provider_cannot_be_synthetic():
    with pytest.raises((FileNotFoundError,RuntimeError)):
        run_case(ROOT/'some-nonexistent-a075',n=16,dt=.001,final_time=.002)

def test_framework_integrity_and_gate_plan():
    from framework_bootstrap import resolve_framework_root
    assert resolve_framework_root().is_dir()
    plan=load_gate_plan(ROOT/'gate_plan.json')
    assert {g.gate_id for g in plan}=={f'G{i}' for i in range(9)}
    ledger=GateLedger(plan)
    ledger.record('G0','PASS')
    ledger.record('G4','NOT_RUN_PREREQUISITE')
    assert ledger.status('G4')=='NOT_RUN_PREREQUISITE'

def test_no_fake_gpu_on_cpu_only():
    import torch
    if torch.cuda.is_available() or (hasattr(torch,'xpu') and torch.xpu.is_available()):
        pytest.skip('Real GPU may be available on this test host')
    with pytest.raises(RuntimeError,match='GPU_NOT_AVAILABLE'):
        detect_device('auto')

def test_separated_geometry_parameters():
    c=json.loads((ROOT/'configs/experiment.json').read_text())
    assert not c['length_scales']['literal_containment_required']
    assert c['length_scales']['canonical_knot_core_radius_m']>c['length_scales']['hadronic_environment_outer_radius_m']
    assert c['length_scales']['horn_major_radius_m']==c['length_scales']['horn_minor_radius_m']
