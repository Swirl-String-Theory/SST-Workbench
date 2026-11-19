"""Explicit PyTorch free-space path. No CPU emulation of the GPU run.

Same discrete equations as NumPy for backend parity; NOT an independent
numerical formulation. Intel Arc: --backend xpu, NVIDIA: --backend cuda.
"""
import math
import numpy as np

class FreeSpaceTorch:
    def __init__(self,n=24,box=6.,rho=1.,backend='xpu',precision='float32',kernel_width_factor=.35):
        import torch
        if backend not in ('xpu','cuda','cpu'):raise ValueError('torch backend xpu/cuda/cpu')
        if backend=='xpu' and (not hasattr(torch,'xpu') or not torch.xpu.is_available()):
            raise RuntimeError('Intel XPU unavailable: NOT_EXECUTED')
        if backend=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA unavailable: NOT_EXECUTED')
        self.torch=torch;self.device=backend;self.n=n;self.box=box;self.rho=rho;self.h=box/n
        self.factor=kernel_width_factor;self.dtype={'float64':torch.float64,'float32':torch.float32}[precision]
        a=np.arange(2*n);a=np.where(a<n,a,a-2*n)*self.h
        r=np.sqrt(np.sum(np.stack(np.meshgrid(a,a,a,indexing='ij'))**2,axis=0))
        from scipy.special import erf
        k=np.empty_like(r);mask=r>1e-14;sigma=self.h*self.factor
        k[mask]=erf(r[mask]/(math.sqrt(2)*sigma))/(4*math.pi*r[mask]);k[~mask]=math.sqrt(2/math.pi)/(4*math.pi*sigma)
        self.K=torch.fft.rfftn(torch.as_tensor(k,dtype=self.dtype,device=self.device))
        self.omega=None;self.t=0.;self.steps=0

    def set_omega(self,w):
        self.omega=self.torch.as_tensor(np.asarray(w),dtype=self.dtype,device=self.device).clone();self.t=0.;self.steps=0

    def diff(self,a,axis):
        # Second-order centered inside; second-order nonperiodic one-sided edges.
        idx=[slice(None)]*a.ndim
        def sl(q):
            t=idx.copy();t[axis]=q;return tuple(t)
        z=self.torch.empty_like(a)
        z[sl(slice(1,-1))]=(a[sl(slice(2,None))]-a[sl(slice(None,-2))])/(2*self.h)
        z[sl(0)]=(-3*a[sl(0)]+4*a[sl(1)]-a[sl(2)])/(2*self.h)
        z[sl(-1)]=(3*a[sl(-1)]-4*a[sl(-2)]+a[sl(-3)])/(2*self.h)
        return z

    def curl(self,a):
        return self.torch.stack([self.diff(a[2],1)-self.diff(a[1],2),self.diff(a[0],2)-self.diff(a[2],0),self.diff(a[1],0)-self.diff(a[0],1)])

    def cross(self,a,b):
        return self.torch.stack([a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]])

    def potential(self,w):
        t=self.torch;n=self.n
        z=t.zeros((3,2*n,2*n,2*n),device=self.device,dtype=self.dtype)
        z[:,:n,:n,:n]=w
        return t.fft.irfftn(t.fft.rfftn(z,dim=(-3,-2,-1))*self.K,s=(2*n,)*3,dim=(-3,-2,-1))[:,:n,:n,:n]*self.h**3

    def fields(self,w=None):
        A=self.potential(self.omega if w is None else w)
        return A,self.curl(A)

    def rhs(self,w):
        _,u=self.fields(w)
        return self.curl(self.cross(u,w))

    def stable_dt(self,cfl=.15,dt_cap=.01):
        _,u=self.fields()
        return min(dt_cap,cfl*self.h/max(float(self.torch.max(self.torch.sum(self.torch.abs(u),dim=0)).item()),1e-12))

    def step(self,dt):
        w=self.omega
        a=self.rhs(w);b=self.rhs(w+.5*dt*a);c=self.rhs(w+.5*dt*b);d=self.rhs(w+dt*c)
        self.omega=w+dt*(a+2*b+2*c+d)/6;self.t+=dt;self.steps+=1

    def diagnostics(self):
        t=self.torch;A,u=self.fields();w=self.omega
        amp=t.sqrt(t.sum(w*w,dim=0))
        boundary=t.zeros((self.n,)*3,dtype=t.bool,device=self.device)
        boundary[:2,:,:]=True;boundary[-2:,:,:]=True;boundary[:,:2,:]=True;boundary[:,-2:,:]=True;boundary[:,:,:2]=True;boundary[:,:,-2:]=True
        divu=sum(self.diff(u[j],j) for j in range(3))
        divw=sum(self.diff(w[j],j) for j in range(3))
        return {'backend':f'torch-{self.device}-{str(self.dtype)}','time':self.t,'step':self.steps,'grid_n':self.n,'dx':self.h,
                'energy_omega_dot_A':float((.5*self.rho*t.sum(w*A)*self.h**3).item()),
                'energy_u2_inside_box':float((.5*self.rho*t.sum(u*u)*self.h**3).item()),
                'helicity_inside_box':float((t.sum(w*u)*self.h**3).item()),
                'enstrophy_inside_box':float((.5*t.sum(w*w)*self.h**3).item()),
                'omega_max':float(t.max(amp).item()),
                'boundary_omega_frac':float((t.max(amp[boundary])/t.clamp(t.max(amp),min=1e-30)).item()),
                'div_u_max':float(t.max(t.abs(divu)).item()),
                'div_omega_max':float(t.max(t.abs(divw)).item())}

    def get_omega_numpy(self):
        return self.omega.detach().cpu().numpy()
