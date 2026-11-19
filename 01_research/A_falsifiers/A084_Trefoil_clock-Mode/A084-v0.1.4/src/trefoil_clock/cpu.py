"""Independent NumPy pseudo-spectral, incompressible inviscid 3D Euler reference.
Rotational Euler: du/dt = P(u x curl u), pressure projected, 2/3 dealiased.
No forcing, no viscosity, periodic boundary; standard RK4.  Screening != certification.
"""
from __future__ import annotations
import numpy as np

class EulerCPU:
    name='numpy_fp64_reference'
    def __init__(self,N,L):
        self.N=N;self.L=L;self.h=L/N
        kv=2*np.pi*np.fft.fftfreq(N,d=self.h)
        self.k=np.meshgrid(kv,kv,kv,indexing='ij')
        self.k2=sum(k*k for k in self.k)
        self.den=np.where(self.k2==0,1.,self.k2)
        inds=np.fft.fftfreq(N)*N
        ii=np.meshgrid(inds,inds,inds,indexing='ij')
        self.mask=(np.abs(ii[0])<N/3)&(np.abs(ii[1])<N/3)&(np.abs(ii[2])<N/3)
    def F(self,a): return np.fft.fftn(a,axes=(-3,-2,-1))
    def I(self,a): return np.fft.ifftn(a,axes=(-3,-2,-1)).real
    def cross(self,a,b):return np.stack([a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]])
    def project_hat(self,ah):
        dot=sum(self.k[i]*ah[i] for i in range(3))
        return np.stack([(ah[i]-self.k[i]*dot/self.den)*self.mask for i in range(3)])
    def project(self,a):return self.I(self.project_hat(self.F(a)))
    def curl_hat(self,uh):
        k=self.k
        return 1j*np.stack([k[1]*uh[2]-k[2]*uh[1],k[2]*uh[0]-k[0]*uh[2],k[0]*uh[1]-k[1]*uh[0]])
    def curl(self,u):return self.I(self.curl_hat(self.F(u)))
    def from_vorticity(self,w):
        wh=self.F(w);kh=self.k
        # uhat = i (k cross what) / k^2, zero mode uhat=0.
        c=1j*np.stack([kh[1]*wh[2]-kh[2]*wh[1], kh[2]*wh[0]-kh[0]*wh[2],kh[0]*wh[1]-kh[1]*wh[0]])
        return self.I(c/self.den*self.mask)
    def rhs(self,u):
        om=self.curl(u)
        return self.project(self.cross(u,om))
    def linear_rhs(self,u,v):
        return self.project(self.cross(v,self.curl(u))+self.cross(u,self.curl(v)))
    def joint_rhs(self,u,v):
        om=self.curl(u);d_om=self.curl(v)
        return (self.project(self.cross(u,om)),
                self.project(self.cross(v,om)+self.cross(u,d_om)))
    def joint_step(self,u,v,dt):
        a,b=self.joint_rhs(u,v)
        c,d=self.joint_rhs(u+dt*a/2,v+dt*b/2)
        e,f=self.joint_rhs(u+dt*c/2,v+dt*d/2)
        g,j=self.joint_rhs(u+dt*e,v+dt*f)
        return (self.project(u+dt*(a+2*c+2*e+g)/6),
                self.project(v+dt*(b+2*d+2*f+j)/6))
    def max_speed(self,u):return float(np.sqrt(np.sum(u*u,axis=0)).max())
    def energy(self,u,rho=1.):return float(rho*.5*self.h**3*np.sum(u*u))
    def helicity(self,u):return float(self.h**3*np.sum(u*self.curl(u)))
    def div_rms(self,u):
        uh=self.F(u)
        return float(np.sqrt(np.mean(self.I(1j*sum(self.k[i]*uh[i] for i in range(3)))**2)))
    def gradient(self,u,axis):return self.I(1j*self.k[axis][None,:,:,:]*self.F(u))
    def fit_translation_residual(self,u):
        # Stationarity gate in a uniformly translating frame only.
        # Rotating-frame relative equilibrium is NOT qualified by this diagnostic.
        rhs=self.rhs(u)
        basis=np.stack([self.gradient(u,i) for i in range(3)])
        gram=np.einsum('aijkl,bijkl->ab',basis,basis)
        forcing=np.einsum('aijkl,ijkl->a',basis,rhs)
        coeff=np.linalg.lstsq(gram,-forcing,rcond=1e-12)[0]
        fit=rhs+np.einsum('a,aijkl->ijkl',coeff,basis)
        residual=float(np.linalg.norm(fit)/max(np.linalg.norm(rhs),1e-20))
        return {'translation_speed':coeff.tolist(),'relative_residual':residual,
                'restriction':'translation-only; rotation not removed'}
