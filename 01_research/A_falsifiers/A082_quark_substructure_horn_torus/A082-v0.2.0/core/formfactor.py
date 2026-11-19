"""Independent NumPy/Scipy reference Fourier kernel. NOT a quark scattering calculation."""
from __future__ import annotations
import numpy as np
from scipy.special import j0

def analytical_ring(n:int, R:float):
    t=2*np.pi*np.arange(n)/n
    return np.column_stack((R*np.cos(t),R*np.sin(t),np.zeros(n,dtype=float)))

def analytical_trefoil_control(n:int, outer_radius:float):
    # T(2,3) torus trefoil: explicitly SYNTHETIC CONTROL, NEVER a Ruban source.
    t=2*np.pi*np.arange(n)/n
    xyz=np.column_stack(((2+.5*np.cos(3*t))*np.cos(2*t),
                         (2+.5*np.cos(3*t))*np.sin(2*t),.5*np.sin(3*t)))
    return xyz*(outer_radius/np.max(np.linalg.norm(xyz,axis=1)))

def load_xyz(path):
    from pathlib import Path
    p=Path(path); z=np.loadtxt(p,comments='#',dtype=np.float64)
    if z.ndim!=2 or z.shape[1]!=3 or not np.isfinite(z).all() or len(z)<32:
        raise ValueError('Not an acceptable Nx3 XYZ knot geometry')
    return z

def scale_outer(x,outer):
    x=np.asarray(x,dtype=np.float64); x=x-x.mean(axis=0)
    mx=np.max(np.linalg.norm(x,axis=1))
    if mx<=0:raise ValueError('degenerate curve')
    return x*(outer/mx)

def arcweights(x):
    ds=np.linalg.norm(np.roll(x,-1,axis=0)-x,axis=1)
    if not np.isfinite(ds).all() or np.any(ds<=0): raise ValueError('degenerate segments')
    return ds/ds.sum(),float(ds.max()),float(ds.sum())

def compute_np(x,q,sigma):
    x=np.asarray(x,dtype=np.float64);q=np.asarray(q,dtype=np.float64)
    w,ds,L=arcweights(x)
    p=q@x.T
    signal=np.sum(w[None,:]*np.exp(1j*p),axis=1)
    envelope=np.exp(-.5*(sigma*np.linalg.norm(q,axis=1))**2)
    return signal*envelope

def ring_exact(q,R,sigma):
    q=np.asarray(q,dtype=float)
    return j0(q*R)*np.exp(-.5*(sigma*q)**2)

def bound(q,sigma):
    return np.exp(-.5*(np.asarray(q)*sigma)**2)
