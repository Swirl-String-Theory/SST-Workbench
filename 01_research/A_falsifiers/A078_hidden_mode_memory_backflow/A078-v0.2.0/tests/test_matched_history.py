"""Adversarial controls for A078-v0.2.0; source atlas and GPU are NOT mocked."""
import numpy as np
import pytest
from experiment.ring_model import (ring_state,base_circulations,matched_nullspace,
     exact_match_pair,evolve,velocity,energy_components)
from experiment.matched_history import jensen_shannon,hist_js,run,analyze
from experiment.convergence import run as converge


def test_hidden_nullspace_rank_and_exact_observable_matching():
    x,gm,gp,m=exact_match_pair()
    assert m['rank']==4 and m['null_dimension']==3
    assert m['matching_error_max_abs']<1e-11
    assert np.array_equal(x,ring_state())
    assert np.linalg.norm(gm-gp)>0.25
    assert np.all(gm[2:]>0) and np.all(gp[2:]>0)
    assert np.max(np.abs(velocity(x,gm)[:2]-velocity(x,gp)[:2]))<1e-11


def test_vary_hidden_circulation_changes_future_but_not_instantaneous_derivative():
    x,gm,gp,_=exact_match_pair()
    f=evolve(x,gm,.4,.02);g=evolve(x,gp,.4,.02)
    assert np.linalg.norm(f[:2]-g[:2])>1e-6
    assert np.linalg.norm(f[:2]-g[:2])<1e-2


def test_time_reversibility_short_time():
    x=ring_state();g=base_circulations()
    y=evolve(x,g,.2,.01)
    z=evolve(y,g,-.2,.01)
    assert np.max(np.abs(z-x))<5e-9


def test_symmetry_and_energy_algebra():
    x,gm,gp,_=exact_match_pair()
    d=energy_components(x,gp)
    assert abs(d['E_total']-(d['E_ring']+d['E_background']+d['E_interaction']))<1e-13
    assert d['E_total']>0


def test_js_properties_and_negative_control():
    a=np.array([10.,5.,1.,2.])
    assert jensen_shannon(a,a)==0.
    b=np.array([1.,3.,8.,6.])
    assert np.isclose(jensen_shannon(a,b),jensen_shannon(b,a),rtol=0,atol=1e-14)
    assert 0<jensen_shannon(a,b)<np.log(2)
    rng=np.random.default_rng(3204);z=rng.normal(0,1,80)
    labels=np.r_[np.zeros(40,int),np.ones(40,int)]
    null=analyze(z,labels,np.linspace(-4,4,25),seed=3200,nperm=99,nboot=29)
    assert 0<=null['permutation_p']<=1


def test_matching_campaign_is_reproducible(tmp_path):
    a=run(tmp_path/'a',n_per_sign=20)
    b=run(tmp_path/'b',n_per_sign=20)
    assert a['n_total']==40
    assert a['statistic']==b['statistic']
    assert a['matching_initial_ring_velocity_inf']<1e-11
    assert a['identical_hidden_negative_control']['permutation_p']>.01
    assert a['screening_pass']
    assert a['physical_authority']=='REGULARIZED_COAXIAL_RING_MODEL_ONLY'


def test_temporal_spatial_and_core_gates_separate(tmp_path):
    c=converge(tmp_path)
    assert c['temporal_gate'] is True
    assert c['spatial_gate'] is False
    assert c['finite_core_euler_gate']=='NOT_EVALUATED'
    assert {z['T_final'] for k in ('spatial','temporal','core_sensitivity') for z in c[k]}=={.4}


def test_bad_input_fail_closed():
    x=ring_state();x[0,0]=-1
    with pytest.raises(ValueError):velocity(x,base_circulations())
    with pytest.raises(ValueError):evolve(ring_state(),base_circulations(),.4,.03)


def test_torch_cpu_is_not_gpu_evidence():
    try:import torch
    except ImportError:pytest.skip('torch unavailable; GPU source remains unexecuted')
    from experiment.torch_gpu import evolve_torch
    x=ring_state();g=base_circulations()
    with pytest.raises(RuntimeError):evolve_torch(x,g,.1,.02,device='cpu')
    q=evolve_torch(x,g,.1,.02,device='cpu',allow_cpu_test=True,precision='float64')
    p=evolve(x,g,.1,.02)
    assert np.max(np.abs(q-p))<1e-11
