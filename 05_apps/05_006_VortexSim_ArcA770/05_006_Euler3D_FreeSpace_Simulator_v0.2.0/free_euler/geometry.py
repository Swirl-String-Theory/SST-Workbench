"""Closed knot centerlines, independent ring and analytic torus family geometry.

Geometry B0 is distinct from any vorticity core radius or Gaussian width.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np


def load_xyz(path: str | Path) -> np.ndarray:
    a = np.loadtxt(path, comments='#', dtype=np.float64)
    if a.ndim != 2 or a.shape[1] != 3 or len(a) < 8 or not np.isfinite(a).all():
        raise ValueError(f'invalid XYZ centerline: {path}')
    if np.linalg.norm(a[0] - a[-1]) < 1e-12:
        a = a[:-1]
    return a


def ring(radius=1.0, n=256, z=0.0):
    t = 2*np.pi*np.arange(n)/n
    return np.column_stack([radius*np.cos(t), radius*np.sin(t), 0*t+z])


def torus(p=2, q=3, R=1.0, b=0.02, n=4096):
    t = 2*np.pi*np.arange(n)/n
    r = R + b*np.cos(q*t)
    return np.column_stack([r*np.cos(p*t), r*np.sin(p*t), b*np.sin(q*t)])


def resample_closed(points, n):
    x = np.asarray(points, dtype=np.float64)
    if n < 16: raise ValueError('n>=16')
    delta = np.roll(x, -1, axis=0)-x
    lengths = np.linalg.norm(delta, axis=1)
    if np.any(lengths < 1e-14): raise ValueError('zero-length edges')
    s = np.r_[0, np.cumsum(lengths)]
    query = np.arange(n)*s[-1]/n
    extended = np.vstack((x,x[0]))
    return np.column_stack([np.interp(query,s,extended[:,i]) for i in range(3)])


def segments(points):
    x = np.asarray(points, dtype=float)
    nxt=np.roll(x,-1,axis=0)
    d=nxt-x
    return (x+nxt)*0.5,d


def length(points):
    return float(np.linalg.norm(np.roll(points,-1,axis=0)-points,axis=1).sum())


def bending_star(points):
    """Polygonal tangent-change discretization of L int kappa**2 ds."""
    x=np.asarray(points, dtype=float)
    d=np.roll(x,-1,axis=0)-x
    ds=np.linalg.norm(d,axis=1)
    t=d/ds[:,None]
    t_prev=np.roll(t,1,axis=0)
    ds_loc=0.5*(ds+np.roll(ds,1))
    return float(ds.sum()*np.sum(np.sum((t-t_prev)**2,axis=1)/ds_loc))


def analytic_torus_integrals(p,q,R,b,n=16384):
    t=2*np.pi*np.arange(n)/n
    a=R+b*np.cos(q*t)
    ap=-b*q*np.sin(q*t)
    app=-b*q*q*np.cos(q*t)
    ct,st=np.cos(p*t),np.sin(p*t)
    v=np.stack([ap*ct-p*a*st,ap*st+p*a*ct,b*q*np.cos(q*t)],axis=1)
    ac=np.stack([(app-p*p*a)*ct-2*p*ap*st,(app-p*p*a)*st+2*p*ap*ct,-b*q*q*np.sin(q*t)],axis=1)
    speed=np.linalg.norm(v,axis=1)
    k2=np.sum(np.cross(v,ac)**2,axis=1)/(speed**6)
    L=speed.mean()*2*np.pi
    I=(k2*speed).mean()*2*np.pi
    return {'length':float(L), 'bend_star':float(L*I), 'bend_integral':float(I)}


def bending_asymptotic(p,q,R,b):
    eps=b/R
    return float(4*np.pi**2*(p*p+(0.5*p*p-1.5*q*q+q**4/p**2)*eps**2))
