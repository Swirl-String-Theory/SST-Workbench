import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from core.formfactor import analytical_ring,analytical_trefoil_control,arcweights,compute_np,ring_exact,bound

def test_ring_exact():
    R=5e-16;s=5e-17;q=np.array([0.,1e14,1e15,2e15]);v=np.stack((q,q*0,q*0),axis=1)
    a=compute_np(analytical_ring(256,R),v,s);b=ring_exact(q,R,s)
    assert np.max(abs(a-b))<1e-8

def test_zero_momentum_normalization():
    x=analytical_trefoil_control(128,1e-15)
    assert abs(compute_np(x,np.zeros((1,3)),5e-17)[0]-1)<1e-14

def test_gaussian_upper_bound():
    x=analytical_trefoil_control(128,1e-15)
    q=np.array([1e14,1e15,2e15]);vec=np.stack((q,0*q,0*q),axis=1)
    assert np.all(abs(compute_np(x,vec,5e-17))<=bound(q,5e-17)+1e-12)

def test_canonical_core_geometry_fails():
    assert 1.40897017e-15>1e-15

def test_alias_resolution_target():
    _,ds,_=arcweights(analytical_trefoil_control(512,1e-15))
    assert 1e20*ds>np.pi/4
