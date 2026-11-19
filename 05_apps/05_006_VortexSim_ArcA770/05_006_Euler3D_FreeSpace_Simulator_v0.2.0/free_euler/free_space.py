"""Experimental truncated-domain 3-D Euler vorticity solver, free-space convolution.

No periodic image interactions. A free-space potential via zero-padded (2N)^3
linear convolution. Derivatives use nonperiodic centered + one-sided stencils.
The finite domain restricts omega to a box, so runs are qualified only when
boundary vorticity is negligible over the reported interval. The kernel uses
a declared *numerical* Gaussian cell-scale mollifier that vanishes as h->0.
This is an exploratory Euler discretization, not a certified infinite-space flow.
"""
from __future__ import annotations
from math import pi, sqrt
import numpy as np
from scipy.special import erf


def derivative(a, ax, h):
    return np.gradient(a,h,axis=ax,edge_order=2)


def curl(a,h):
    return np.stack([derivative(a[2],1,h)-derivative(a[1],2,h),
                     derivative(a[0],2,h)-derivative(a[2],0,h),
                     derivative(a[1],0,h)-derivative(a[0],1,h)])


def div(a,h):
    return sum(derivative(a[j],j,h) for j in range(3))


def cross(a,b):
    return np.stack([a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]])


def gaussian_vorticity(components, n=24, box=6., sigma=0.40, gamma=1., max_samples=256):
    """Continuum solenoidal Gaussian line-current discretized on cell centers."""
    from .geometry import resample_closed,segments
    h=box/n; coords=(np.arange(n)+.5)*h-box/2
    xyz=np.stack(np.meshgrid(coords,coords,coords,indexing='ij'),axis=-1)
    out=np.zeros((3,n,n,n),dtype=np.float64)
    norm=(2*pi*sigma*sigma)**-1.5
    for component in components:
        x,d=segments(resample_closed(component,max_samples))
        for mid,dx in zip(x,d):
            r2=np.sum((xyz-mid)**2,axis=-1)
            blob=np.exp(-r2/(2*sigma*sigma))*gamma*norm
            for k in range(3):out[k]+=blob*dx[k]
    return out


class FreeSpaceNumPy:
    def __init__(self,n=24,box=6.,rho=1.,kernel_width_factor=0.35):
        if n < 8 or n%2: raise ValueError('n must be even and >=8')
        self.n=n;self.box=float(box);self.h=self.box/n;self.rho=rho
        self.t=0.;self.steps=0;self.omega=None
        self.kernel_width_factor=kernel_width_factor
        # grid-offset 0..n-1 and -(n-1)..-1; zero padding removes all wrap interactions
        coord=np.arange(2*n);coord=np.where(coord<n,coord,coord-2*n)*self.h
        d=np.stack(np.meshgrid(coord,coord,coord,indexing='ij'))
        r=np.sqrt(np.sum(d*d,axis=0))
        sigma=self.h*kernel_width_factor
        kernel=np.empty_like(r)
        mask=r>1e-14
        kernel[mask]=erf(r[mask]/(sqrt(2)*sigma))/(4*pi*r[mask])
        kernel[~mask]=sqrt(2/pi)/(4*pi*sigma)
        self.kernel_hat=np.fft.rfftn(kernel)

    def set_omega(self,omega,enforce_solenoidal=True):
        a=np.asarray(omega,dtype=np.float64)
        if a.shape!=(3,self.n,self.n,self.n) or not np.isfinite(a).all(): raise ValueError('omega shape or finite check failed')
        self.initial_projection_relative_change=0.0
        if enforce_solenoidal:
            # Discrete divergence of a continuum line deposit is not exactly zero.
            # Reconstruct via the discrete curl of its free-space potential velocity.
            # This changes the represented profile and MUST be reported.
            solenoidal=curl(curl(self.potential(a),self.h),self.h)
            self.initial_projection_relative_change=float(np.linalg.norm(solenoidal-a)/max(np.linalg.norm(a),1e-30))
            a=solenoidal
        self.omega=a.copy();self.t=0.;self.steps=0

    def potential(self,omega):
        n=self.n
        tmp=np.zeros((3,2*n,2*n,2*n),dtype=np.float64)
        tmp[:,:n,:n,:n]=omega
        ah=np.fft.rfftn(tmp,axes=(-3,-2,-1))*self.kernel_hat
        return np.fft.irfftn(ah,s=(2*n,)*3,axes=(-3,-2,-1))[:,:n,:n,:n]*self.h**3

    def fields(self,omega=None):
        w=self.omega if omega is None else omega
        A=self.potential(w)
        u=curl(A,self.h)
        return A,u

    def rhs(self,w):
        A,u=self.fields(w)
        return curl(cross(u,w),self.h)

    def diagnostics(self):
        A,u=self.fields()
        omega=self.omega
        sh=(slice(None),slice(None),slice(None))
        # Boundary shell (one cell) identifies whether free-space truncation is being approached.
        boundary=np.zeros((self.n,)*3,dtype=bool)
        for ax in range(3):
            v=[slice(None)]*3; v[ax]=slice(0,2); boundary[tuple(v)]=True
            v[ax]=slice(-2,None);boundary[tuple(v)]=True
        amp=np.sqrt(np.sum(omega**2,axis=0))
        return {'time':self.t,'step':self.steps,'backend':'numpy-fp64',
                'grid_n':self.n,'box':self.box,'dx':self.h,
                'initial_solenoidal_reconstruction_change':self.initial_projection_relative_change,'kernel_mollifier_sigma':self.h*self.kernel_width_factor,
                'energy_omega_dot_A':float(0.5*self.rho*np.sum(omega*A)*self.h**3),
                'energy_u2_inside_box':float(0.5*self.rho*np.sum(u*u)*self.h**3),
                'helicity_inside_box':float(np.sum(u*omega)*self.h**3),
                'enstrophy_inside_box':float(0.5*np.sum(omega**2)*self.h**3),
                'omega_max':float(amp.max()),
                'boundary_omega_frac':float(np.max(amp[boundary])/max(float(amp.max()),1.e-100)),
                'div_u_max':float(np.max(np.abs(div(u,self.h)))),
                'div_omega_max':float(np.max(np.abs(div(omega,self.h))))}

    def stable_dt(self,cfl=0.15,dt_cap=0.01):
        _,u=self.fields()
        return min(dt_cap,cfl*self.h/max(float(np.max(np.sum(np.abs(u),axis=0))),1e-12))

    def step(self,dt):
        if not (np.isfinite(dt) and dt>0):raise ValueError('dt positive finite')
        w=self.omega
        a=self.rhs(w);b=self.rhs(w+.5*dt*a);c=self.rhs(w+.5*dt*b);d=self.rhs(w+dt*c)
        self.omega=w+dt*(a+2*b+2*c+d)/6
        self.t+=dt;self.steps+=1
        if not np.isfinite(self.omega).all():raise FloatingPointError('nonfinite Euler state')
