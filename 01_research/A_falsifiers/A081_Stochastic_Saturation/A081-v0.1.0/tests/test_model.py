import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from falsifier import ring, trefoil, velocity, impulse, length, model_exponential, Config, synthetic_controls, simulate

def test_closed_inputs_and_dimensions():
    for c in (ring(48),trefoil(48)):
        assert c.shape==(48,3)
        assert np.isfinite(c).all()
        assert length(c)>0

def test_ring_translates_correct_direction():
    c=ring(64)
    v=velocity([c],[1.0],0.125)[0]
    assert v[:,2].mean()>0
    assert np.max(np.abs(v[:,2]-v[:,2].mean()))<1e-11

def test_ring_has_no_initial_impulse_tilt():
    ii=impulse([ring(48)],[1.0])
    assert abs(ii[0])<1e-12 and abs(ii[1])<1e-12 and ii[2]>0

def test_model_initial_and_final():
    assert model_exponential(np.array([0]),3.0,2.0)[0]==0
    assert np.isclose(model_exponential(np.array([30]),3.0,2.0)[0],3,atol=1e-5)

def test_synthetic_controls_discriminating():
    c=synthetic_controls(Config())
    assert c['synthetic_positive']['fit']['saturation_supported_statistically']
    assert not c['synthetic_oscillatory_negative']['fit']['saturation_supported_statistically']

def test_short_ring_nearly_keeps_length():
    c=Config(n=32,dt=0.01,t_end=0.04,sample_count=5)
    s=simulate('ring',c)
    assert max(abs(x['Q']) for x in s)<1e-5
