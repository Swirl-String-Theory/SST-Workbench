from pathlib import Path
import math,os,tempfile
import numpy as np
import pytest
from src.finite_core import resolution,loop_length,events_from_separations,GPU
from src.finite_core_workflow import suite_cases,scenario,parity,gate_assessment,run_paths,seal,verify_lane
from src.models import compare_candidates


def test_core_resolution_nominal_and_retained():
    d=resolution(256,4.,.10)
    assert d['resolution_screen']
    assert d['retained_sigma_cells']==pytest.approx(4.26666666666)
    assert d['retained_ruban_minor_cells']>4

def test_underresolved_must_not_pass():
    assert not resolution(96,4,.1)['resolution_screen']

def test_reject_sigma_not_less_than_minor():
    with pytest.raises(ValueError):resolution(256,4,.154)

def test_reject_odd_grid():
    with pytest.raises(ValueError):resolution(257,4,.1)

def test_closed_curve_length_translation_invariant():
    ang=np.arange(64)*2*np.pi/64
    a=np.c_[np.cos(ang),np.sin(ang),np.zeros_like(ang)]
    assert loop_length(a)==pytest.approx(loop_length(a+np.array([4,-2,10])))

def test_paired_geometry_from_plan():
    p=suite_cases('interaction'); assert len(p)==1
    assert p[0]['pair']=='trefoil_ring'
    assert p[0]['final_time']>=1

def test_qualification_min_three_resolved():
    s=suite_cases('qualification')
    g=[x for x in s if x['id'].startswith('grid_')]
    assert len(g)>=3
    assert all(resolution(x['n'],x['box_length'],x['sigma'])['resolution_screen'] for x in g)

def test_suite_time_integral():
    for suite in ['smoke','pilot','qualification','interaction']:
        for sc in suite_cases(suite):
            assert round(sc['final_time']/sc['dt'])*sc['dt']==pytest.approx(sc['final_time'])

def test_no_events_when_only_zero_minima():
    ev=events_from_separations(np.arange(8),np.ones(8),.1)
    assert ev['count']==0 and ev['status']!='EVENT_SCREEN_ONLY'

def test_repeated_near_approaches():
    d=[.6,.2,.6,.6,.2,.6,.6,.2,.6,.6,.2,.6]
    ev=events_from_separations(np.arange(len(d)),d,.1)
    assert ev['count']==4
    assert ev['status']=='EVENT_SCREEN_ONLY'

def test_parity_matching_time_and_modes():
    t=np.arange(5)*.1;modes=np.ones((4,4,4,3),dtype=np.complex128)
    a={'time':t,'q':np.arange(5)*.01,'modes':modes}
    assert parity(a,a)['status']=='SCREEN_PASS'
    b={**a,'q':a['q']+.2}
    assert parity(a,b)['status']=='SCREEN_FAIL'

def test_parity_wrong_times():
    a={'time':np.arange(5),'q':np.zeros(5),'modes':np.ones((2,2,2,3))}
    b={'time':np.arange(5)+.2,'q':np.zeros(5),'modes':np.ones((2,2,2,3))}
    assert parity(a,b)['status']=='FAIL_TIME_AXIS'

def test_models_insufficient_samples_no_claim():
    assert compare_candidates(np.arange(4),np.zeros(4))['status']=='NOT_EVALUABLE'

def test_exponential_recovery_approximation():
    t=np.linspace(0,2,60);q=.4*(-np.expm1(-t/.6))
    r=compare_candidates(t,q)
    assert r['status'].startswith('EXPLORATORY')
    assert r['models']['exponential']['tau']==pytest.approx(.6,rel=.05)

def test_invalid_run_id_no_duplicates(tmp_path):
    with tempfile.TemporaryDirectory(prefix='a081v3_') as short:
        stage,zip_path=run_paths(tmp_path/'outputs',short,'20261112T000000000000Z')
        assert stage.exists() and not zip_path.exists()
        (stage/'foo.json').write_text('{}')
        seal(stage,zip_path)
        with pytest.raises(FileExistsError):run_paths(tmp_path/'outputs',short,'20261112T000000000000Z')

def test_no_cpu_emulation_for_missing_arc():
    # The interface accepts only Arc or CUDA; it MUST NOT advertise CPU as GPU.
    with pytest.raises(ValueError):GPU(np.zeros((16,16,16,3),dtype=complex),{'n':16,'box_length':4,'dt':.1},'cpu')

def test_one_actual_cpu_euler_smoke_if_a075_available(tmp_path):
    a=os.environ.get('SST_A075_ROOT')
    if not a or not (Path(a)/'experiment'/'euler3d.py').exists():
        pytest.skip('external pinned A075 source not present; no false PASS')
    from src.finite_core import simulate
    sc=suite_cases('smoke')[0]
    d=simulate(sc,a,'python',tmp_path/'actual_cpu')
    assert d['algorithm']=='ROTATIONAL_FORM_FOURIER_GALERKIN_RK4_2OVER3'
    assert d['materiality'].startswith('FULL_VORTICITY_FIELD_EVOLVED')
    assert d['energy_drift_rel']<.02
    assert verify_lane(tmp_path/'actual_cpu')['time'].shape[0]>=2

def test_two_backend_gpu_preflight_never_cpu_fallback():
    from src.finite_core_workflow import gpu_preflight
    with pytest.raises(ValueError):gpu_preflight('cpu')


def test_generator_large_solve_stays_cost_gated(tmp_path):
    from src.generator_baseline import run_generator_baseline
    sc=scenario('large',128,4,.1,.08,.002)
    with pytest.raises(RuntimeError,match='CONFIRMED_COST'):
        run_generator_baseline(sc,'UNAVAILABLE','UNAVAILABLE',tmp_path/'baseline',confirmed_cost=False)


def test_one_paired_mixed_core_reference_if_a075_available(tmp_path):
    a=os.environ.get('SST_A075_ROOT')
    if not a or not (Path(a)/'experiment'/'euler3d.py').exists():
        pytest.skip('external pinned A075 source not present')
    from src.finite_core import simulate
    sc=scenario('paired',32,4,.10,.004,.002,pair='trefoil_ring',profile='bi_gaussian',stride=1)
    r=simulate(sc,a,'python',tmp_path/'paired')
    assert r['core_profile']['profile_family']=='bi_gaussian'
    assert r['events']['status']!='EVENT_SCREEN_ONLY'
    assert verify_lane(tmp_path/'paired')['diagnostics']['source']['shared_initial_field']
