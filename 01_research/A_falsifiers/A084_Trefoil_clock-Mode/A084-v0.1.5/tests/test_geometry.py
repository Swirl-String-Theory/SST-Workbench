import numpy as np
from trefoil_clock.geometry import ruban,curve_properties,centerline_vorticity

def test_ruban_is_t23_and_closed():
 t=np.linspace(0,2*np.pi,100,endpoint=False)
 x=ruban(t)
 assert np.isfinite(x).all()
 assert np.linalg.norm(ruban(np.array([0.]))-ruban(np.array([2*np.pi])))<1e-12
 assert np.allclose(np.linalg.norm(x-ruban(t+np.pi),axis=1),.308,atol=1e-12)

def test_ropelength_bound():
 p=curve_properties()
 assert abs(p['length']-12.9010271)<2e-5
 assert p['ropelength_lower_bound']>41

def test_mollified_vorticity_periodic_and_mean_zero():
 w=centerline_vorticity(16,5.,.13,Gamma=1.)
 assert np.isfinite(w).all()
 assert np.max(np.abs(w.mean(axis=(1,2,3))))<1e-8
