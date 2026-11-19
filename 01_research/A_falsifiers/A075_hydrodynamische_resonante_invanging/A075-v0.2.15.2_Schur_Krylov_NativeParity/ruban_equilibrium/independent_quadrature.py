"""A075-v0.2.13 independent numerical quadrature for regularized Ruban Eq.(9).

Two mathematical quadrature rules for SAME continuous Fourier interpolant:
  (1) periodic equispaced trapezoidal (prior v0.2.12)
  (2) composite Gauss-Legendre panels, independently evaluated at off-grid nodes.
Gauss integration weights include dtheta. Local curvature term is identical and
not part of the quadrature discrepancy. Numba accelerates the pairwise sum only.
No change to the differential equation or delta/Gamma normalizations.
"""
from __future__ import annotations
import math
import numpy as np
from numpy.polynomial.legendre import leggauss
from .core import derivative, GAMMA, DELTA, LAMBDA, LOCAL_COEFFICIENT
from .high_order import validate
try:
    from numba import njit
except ImportError:
    njit = None
if njit is not None:
    @njit(cache=True)
    def _numba_sum(src, dl, target, delta):
        # IMPORTANT: source_count can be 4N or 6N, target_count=N.
        # Prior fast_field._sum assumed source_count == target_count and is
        # NOT a valid rectangular quadrature backend.
        nt=target.shape[0]
        ns=src.shape[0]
        out=np.zeros((nt,3), dtype=np.float64)
        dd=delta*delta
        for i in range(nt):
            a=b=c=0.0
            for j in range(ns):
                rx=target[i,0]-src[j,0]
                ry=target[i,1]-src[j,1]
                rz=target[i,2]-src[j,2]
                inv=.5/((rx*rx+ry*ry+rz*rz+dd)**1.5)
                a+=(dl[j,1]*rz-dl[j,2]*ry)*inv
                b+=(dl[j,2]*rx-dl[j,0]*rz)*inv
                c+=(dl[j,0]*ry-dl[j,1]*rx)*inv
            out[i,0]=a
            out[i,1]=b
            out[i,2]=c
        return out
else:
    _numba_sum=None


def spectral_at(x, theta, order=0):
    """Real trigonometric interpolation of uniform-theta real periodic samples."""
    x = np.asarray(x, dtype=float)
    theta = np.asarray(theta, dtype=float)
    if x.ndim != 2 or x.shape[1] != 3 or x.shape[0] % 2 or theta.ndim != 1:
        raise ValueError('Only even-N (N,3) Fourier periodic curves and 1D theta supported')
    n = len(x)
    coeff = np.fft.rfft(x, axis=0) / n
    k = np.arange(len(coeff), dtype=float)
    mult = np.full(len(coeff), 2.0); mult[0]=1.;mult[-1]=1.
    # Nyquist cosine mode: real Fourier basis of even-N interpolant.
    # k>0 Nyquist coefficient is real; derivative of its cosine is represented
    # as real part of (ik)^order * exp(ik theta).
    coeff[-1] = coeff[-1].real
    out = np.empty((len(theta),3))
    for begin in range(0,len(theta),512):
        tt=theta[begin:begin+512]
        harmonics=np.exp(1j*tt[:,None]*k[None,:])
        out[begin:begin+len(tt)]=(harmonics @ (coeff*mult[:,None]*(1j*k[:,None])**order)).real
    return out


def quadrature_nodes(n,order):
    if n < 32 or n%2 or order not in (2,4,6,8):
        raise ValueError('n even>=32, Gauss order 2,4,6,8')
    z,w=leggauss(order)
    h=2*math.pi/n
    t=((np.arange(n)[:,None]+.5+.5*z[None,:])*h).ravel()
    weights=np.tile(w*h/2,n)
    return t,weights


def weighted_biot_savart(target, src, tangent_dl, delta, block=24, accelerator=True):
    if _numba_sum is not None and accelerator:
        return _numba_sum(np.asarray(src,dtype=float),np.asarray(tangent_dl,dtype=float),np.asarray(target,dtype=float),float(delta))
    out=np.empty_like(target)
    for a in range(0,len(target),block):
        r=target[a:a+block,None,:]-src[None,:,:]
        den=(np.sum(r*r,axis=-1)+delta*delta)**1.5
        out[a:a+block]=.5*np.sum(np.cross(tangent_dl[None,:,:],r)/den[:,:,None],axis=1)
    return out


def local_coefficient(delta, Lambda=LAMBDA):
    if not 0 < delta < 1 or not np.isfinite(delta):
        raise ValueError('Must have 0<delta<1 in R0=1 units')
    return .5*(Lambda-math.log(1/delta))


def field_gauss(x, delta=DELTA, order=4, *, fixed_local=False, accelerator=True):
    x, speed=validate(x)
    theta,weights=quadrature_nodes(len(x),order)
    src=spectral_at(x,theta,0)
    tang=spectral_at(x,theta,1)*weights[:,None]
    out=weighted_biot_savart(x,src,tang,delta,accelerator=accelerator)
    d1=derivative(x,1);d2=derivative(x,2)
    loc=LOCAL_COEFFICIENT if fixed_local else local_coefficient(delta)
    out+=loc*np.cross(d1,d2)/(speed**3)[:,None]
    return out


def field_periodic(x,delta=DELTA,*,accelerator=True):
    x,speed=validate(x)
    dl=derivative(x,1)*(2*math.pi/len(x))
    out=weighted_biot_savart(x,x,dl,delta,accelerator=accelerator)
    d1=derivative(x,1);d2=derivative(x,2)
    out+=local_coefficient(delta)*np.cross(d1,d2)/(speed**3)[:,None]
    return out


def independent_error(x, delta=DELTA,order_a=4,order_b=6, accelerator=True):
    """Same X and same local term: independently integrated quadrature discrepancy."""
    a=field_periodic(x,delta,accelerator=accelerator)
    b=field_gauss(x,delta,order_a,accelerator=accelerator)
    c=field_gauss(x,delta,order_b,accelerator=accelerator)
    d1=derivative(x)
    speed=np.linalg.norm(d1,axis=1)
    t=d1/speed[:,None]
    def rms(diff):
        diff=diff-np.sum(diff*t,axis=1)[:,None]*t
        return float(np.sqrt(np.sum(speed*np.sum(diff*diff,axis=1))/np.sum(speed))/GAMMA)
    return {'trap_gauss4_normal_rms':rms(a-b),'gauss4_gauss6_normal_rms':rms(b-c),
            'trap_gauss4_max_velocity':float(np.max(np.linalg.norm(a-b,axis=1))),
            'gauss4_gauss6_max_velocity':float(np.max(np.linalg.norm(b-c,axis=1))),
            'backend':'numba' if accelerator and _numba_sum is not None else 'numpy',
            'gauss_order_a':order_a,'gauss_order_b':order_b}
