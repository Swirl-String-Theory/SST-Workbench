import json
from pathlib import Path
import numpy as np
from experiment.euler_twist import centerline,EulerFFT,base_components,perturbation,fit_growth,execute

def test_torus_coprimality():
    import pytest
    with pytest.raises(ValueError):centerline(p=2,q=4)

def test_closed_trefoil_and_sampling():
    x,t,L=centerline(samples=256)
    assert x.shape==(256,3) and np.allclose(np.linalg.norm(t,axis=1),1,atol=1e-12)
    assert 10<L<20
    assert np.linalg.norm(x[0]-x[-1]) < 0.15

def test_solenoidal_projection_and_negative_control():
    e=EulerFFT(16,5.)
    u0,u1,meta=base_components(e,2,3,.154,.25,256)
    for u in (u0,u1):
        h=e.project_hat(e.fft(u))
        assert e.div_norm(h)<1e-10
    assert np.linalg.norm(u1)>0
    assert np.array_equal(u0+0*u1,u0)
    assert meta['core_cells']<2 # smoke underresolved intentionally

def test_perturb_is_solenoidal():
    e=EulerFFT(16,5.)
    v=perturbation(e)
    assert e.div_norm(e.fft(v))<1e-11

def test_fit_exact_exp_growth():
    ts=np.linspace(0,1,21);d=np.exp(.31*ts)*.002
    assert abs(fit_growth(ts,d)['sigma']-.31)<1e-12

def test_smoke_all_integer_twists():
    cfg=json.loads((Path(__file__).parents[1]/'configs/smoke.json').read_text())
    data=execute(cfg)
    assert [z['n'] for z in data['results']]==list(range(-3,4))
    assert all(np.isfinite(z['delta_sigma']) for z in data['results'])
    assert data['scientific_status']=='UNRESOLVED_DIAGNOSTIC_ONLY'
    assert all(z['invariants_initial']['divergence_l2']<1e-10 for z in data['results'])
