"""Genuine Torch device (CUDA or Intel XPU) 3D Euler evaluator.
No CPU emulation or automatic device fallback; all FFT and RK4 operations on GPU.
GPU FP32 is screening only; CUDA FP64 opt-in; XPU precision reported explicitly.
"""
from __future__ import annotations
import numpy as np

class EulerGPU:
  def __init__(self,N,L,device='cuda',precision='fp32'):
    import torch
    if device not in ('cuda','xpu'):raise RuntimeError('GPU must be cuda or xpu')
    if device=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA DEVICE NOT PRESENT')
    if device=='xpu' and (not hasattr(torch,'xpu') or not torch.xpu.is_available()):
        raise RuntimeError('INTEL XPU DEVICE NOT PRESENT')
    if precision not in ('fp32','fp64'):raise ValueError('precision must be fp32/fp64')
    self.t=torch;self.device=torch.device(device);self.N=N;self.L=L;self.h=L/N
    self.dtype=torch.float64 if precision=='fp64' else torch.float32
    self.name=f'{device}_{precision}_torch_real_gpu'
    kv=2*np.pi*torch.fft.fftfreq(N,d=self.h,device=self.device,dtype=self.dtype)
    self.k=torch.meshgrid(kv,kv,kv,indexing='ij')
    self.k2=sum(k*k for k in self.k)
    self.den=torch.where(self.k2==0,torch.ones_like(self.k2),self.k2)
    inds=torch.fft.fftfreq(N,device=self.device)*N
    ii=torch.meshgrid(inds,inds,inds,indexing='ij')
    self.mask=(ii[0].abs()<N/3)&(ii[1].abs()<N/3)&(ii[2].abs()<N/3)
  def array(self,x):return self.t.as_tensor(x,device=self.device,dtype=self.dtype)
  def host(self,x):return x.detach().cpu().numpy()
  def F(self,a):return self.t.fft.fftn(a,dim=(-3,-2,-1))
  def I(self,a):return self.t.fft.ifftn(a,dim=(-3,-2,-1)).real
  def cross(self,a,b):
    return self.t.stack((a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]))
  def project_hat(self,ah):
    dot=sum(self.k[i]*ah[i] for i in range(3))
    return self.t.stack([(ah[i]-self.k[i]*dot/self.den)*self.mask for i in range(3)])
  def project(self,a):return self.I(self.project_hat(self.F(a)))
  def curl(self,u):
    uh=self.F(u);k=self.k
    return self.I(1j*self.t.stack((k[1]*uh[2]-k[2]*uh[1],k[2]*uh[0]-k[0]*uh[2],k[0]*uh[1]-k[1]*uh[0])))
  def from_vorticity(self,w):
    wh=self.F(w);k=self.k
    c=1j*self.t.stack((k[1]*wh[2]-k[2]*wh[1],k[2]*wh[0]-k[0]*wh[2],k[0]*wh[1]-k[1]*wh[0]))
    return self.I(c/self.den*self.mask)
  def joint_rhs(self,u,v):
    om=self.curl(u);dom=self.curl(v)
    return self.project(self.cross(u,om)), self.project(self.cross(v,om)+self.cross(u,dom))
  def joint_step(self,u,v,dt):
    a,b=self.joint_rhs(u,v)
    c,d=self.joint_rhs(u+dt*a/2,v+dt*b/2)
    e,f=self.joint_rhs(u+dt*c/2,v+dt*d/2)
    g,j=self.joint_rhs(u+dt*e,v+dt*f)
    return self.project(u+dt*(a+2*c+2*e+g)/6),self.project(v+dt*(b+2*d+2*f+j)/6)
  def max_speed(self,u):
    # Device-side reduction; only one scalar is transferred to the host.
    return float(self.t.sqrt((u*u).sum(dim=0)).max().item())
  def energy(self,u,rho=1.):return float((.5*rho*self.h**3*(u*u).sum()).item())
  def helicity(self,u):return float((self.h**3*(u*self.curl(u)).sum()).item())
  def div_rms(self,u):
    uh=self.F(u)
    return float((self.I(1j*sum(self.k[i]*uh[i] for i in range(3))).square().mean().sqrt()).item())
  def gradient(self,u,axis):return self.I(1j*self.k[axis][None,:,:,:]*self.F(u))
  def fit_translation_residual(self,u):
    rhs=self.project(self.cross(u,self.curl(u)))
    basis=self.t.stack([self.gradient(u,i) for i in range(3)])
    basis_np=self.host(basis)
    rhs_np=self.host(rhs)
    gram=np.einsum('aijkl,bijkl->ab',basis_np,basis_np)
    force=np.einsum('aijkl,ijkl->a',basis_np,rhs_np)
    coeff=np.linalg.lstsq(gram,-force,rcond=1e-12)[0]
    fit=rhs_np+np.einsum('a,aijkl->ijkl',coeff,basis_np)
    res=float(np.linalg.norm(fit)/max(np.linalg.norm(rhs_np),1e-20))
    return {'translation_speed':coeff.tolist(),'relative_residual':res,
            'restriction':'translation-only; rotation not removed'}
