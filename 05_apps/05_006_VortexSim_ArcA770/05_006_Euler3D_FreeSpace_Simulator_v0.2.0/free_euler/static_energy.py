"""Exact free-space double line integral for Gaussian-smoothed closed vortex lines.

Sources: omega(x)=sum Gamma int T(s) G_sigma(x-X(s))ds; each closed source
is exactly solenoidal in the continuum. K_ij(r)=erf(r/(sqrt(2)*sqrt(si^2+sj^2)))/r.
The numerical line integral is midpoint quadrature, NOT a 3-D Euler time solver.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import sqrt, pi
import numpy as np
from scipy.special import erf
from .geometry import segments, length, bending_star, resample_closed

@dataclass(frozen=True)
class Profile:
    name: str
    widths: tuple[float,...]
    weights: tuple[float,...]

    def __post_init__(self):
        if len(self.widths)!=len(self.weights) or min(self.widths)<=0 or min(self.weights)<0 or not np.isclose(sum(self.weights),1):
            raise ValueError('normalized positive Gaussian mixture required')


def profile(name, sigma):
    if name=='gaussian': return Profile('gaussian',(sigma,),(1.0,))
    if name=='mixture': return Profile('mixture',(0.5*sigma,np.sqrt(1.75)*sigma),(0.5,0.5))
    raise ValueError('profile is gaussian or mixture')


def _kernel(r, p:Profile):
    k=np.zeros_like(r)
    for a,wa in zip(p.widths,p.weights):
        for b,wb in zip(p.widths,p.weights):
            width=np.hypot(a,b)
            v=np.empty_like(r)
            ok=r>1e-13
            v[ok]=erf(r[ok]/(sqrt(2)*width))/r[ok]
            v[~ok]=sqrt(2/pi)/width
            k+=wa*wb*v
    return k


def pair_energy(c1,c2,p:Profile,rho=1.0,gamma1=1.0,gamma2=1.0,chunk=128):
    """Bilinear integral E_ij, total energy = sum_i E_ii + 2 sum_{i<j} E_ij."""
    x,dx=segments(c1);y,dy=segments(c2)
    val=0.0
    for i in range(0,len(x),chunk):
        d=x[i:i+chunk,None,:]-y[None,:,:]
        r=np.sqrt(np.einsum('ijk,ijk->ij',d,d))
        dot=dx[i:i+chunk]@dy.T
        val+=np.sum(dot*_kernel(r,p))
    return float(rho*gamma1*gamma2*val/(8*pi))


def energy_components(components,p:Profile,rho=1.,gammas=None,chunk=128):
    n=len(components)
    g=[1.]*n if gammas is None else gammas
    if len(g)!=n: raise ValueError('wrong number of circulations')
    diagonal=[];off=[]
    for i in range(n):
        diagonal.append(pair_energy(components[i],components[i],p,rho,g[i],g[i],chunk))
        for j in range(i):
            off.append({'i':j,'j':i,'cross_energy':2*pair_energy(components[j],components[i],p,rho,g[j],g[i],chunk)})
    return {'self':diagonal,'mutual':off,'total':float(sum(diagonal)+sum(o['cross_energy'] for o in off))}


def static_record(components,p:Profile,rho=1.0,gamma=1.0,R0=1.,n=256):
    c=[resample_closed(x,n) for x in components]
    e=energy_components(c,p,rho,[gamma]*len(c))
    L=sum(length(x) for x in c)
    bend=L*sum(bending_star(x)/length(x) for x in c) # total length times summed integral
    # For mixtures the defined reference sigma is second-moment matched to gaussian.
    sigma=p.widths[0] if p.name=='gaussian' else p.widths[0]*2
    e_ren=4*pi*e['total']/(rho*gamma**2)-L*np.log(R0/sigma)
    return {'profile':p.name,'sigma':sigma,'n_per_component':n,'length':L,'bending_star':bend,
            'energy':e['total'],'energy_ren_length':e_ren,'energy_ren_per_length':e_ren/L,
            'E_self_components':e['self'],'E_mutual_components':e['mutual'],
            'note':'all energies from one quadratic Biot-Savart functional; do not add bend/twist/core terms again'}
