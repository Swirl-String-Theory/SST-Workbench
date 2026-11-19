"""Accelerated *same* Fourier-curve Gauss--Legendre quadrature.

For each Gauss offset, evaluate the band-limited trigonometric polynomial
using the Fourier shift theorem, not a new geometric approximation.
The reference off-grid matrix-evaluation implementation is kept untouched
in independent_quadrature.py and compared in separate tests.
"""
from __future__ import annotations
import math
import numpy as np
from numpy.polynomial.legendre import leggauss
from .core import GAMMA, DELTA, LAMBDA, LOCAL_COEFFICIENT, derivative
from .high_order import validate
from .independent_quadrature import weighted_biot_savart, local_coefficient


def shifted_gauss_nodes(x, order=4, *, geometry=True):
    if geometry:
        x, speed = validate(x)
    else:
        x=np.asarray(x,dtype=float)
        if x.ndim!=2 or x.shape[1]!=3 or len(x)<32 or len(x)%2 or not np.isfinite(x).all():
            raise ValueError("JVP source must be finite even-N three-vector samples")
    n=len(x)
    if order not in (2,4,6,8): raise ValueError('GL order must be 2,4,6,8')
    z,w=leggauss(order)
    h=2*math.pi/n
    theta_offsets=.5*h*(1+z)
    freqs=np.fft.fftfreq(n,d=1/n)
    X=np.fft.fft(x,axis=0)
    # Index order: (j=0,m=0..order-1),(j=1,m=0..)
    source=np.empty((n,order,3))
    dls=np.empty((n,order,3))
    for m,(alpha,weight) in enumerate(zip(theta_offsets,w)):
        phase=np.exp(1j*freqs*alpha)
        source[:,m,:]=np.fft.ifft(X*phase[:,None],axis=0).real
        d1=np.fft.ifft(X*(1j*freqs*phase)[:,None],axis=0).real
        dls[:,m,:]=d1*(.5*h*weight)
    return source.reshape(-1,3),dls.reshape(-1,3)


def field_gauss_fast(x, delta=DELTA, order=4, *, accelerator=True):
    x, speed=validate(x)
    if not np.isfinite(delta) or not 0<delta<1:raise ValueError('0<delta<1 required')
    src, dl=shifted_gauss_nodes(x,order=order)
    out=weighted_biot_savart(x,src,dl,delta,accelerator=accelerator)
    d1=derivative(x);d2=derivative(x,2)
    out+=local_coefficient(delta)*np.cross(d1,d2)/(speed**3)[:,None]
    return out
