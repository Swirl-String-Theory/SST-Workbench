"""Actual GPU full-field incompressible spectral Euler evolution, independent torch kernel.
Requires verified A075 initial state, real NVIDIA CUDA or Intel Arc XPU with FP64 FFT.
No CPU fallback, no FP32->FP64 label substitution, no scientific PASS by device detect.
"""
from __future__ import annotations
import math
import numpy as np
from euler_v0_4_0.adapters import Adapter,check_source
from core.euler_campaign import estimated_memory_gib, rk4_step

def detect_device(preferred='auto'):
    import torch
    if preferred in ('auto','cuda') and torch.cuda.is_available():
        return torch.device('cuda:0'),'cuda',torch.cuda.get_device_name(0)
    if preferred in ('auto','xpu') and hasattr(torch,'xpu') and torch.xpu.is_available():
        return torch.device('xpu:0'),'xpu',torch.xpu.get_device_name(0)
    raise RuntimeError(f'GPU_NOT_AVAILABLE_OR_WRONG_PROVIDER preferred={preferred}; no CPU fallback')

class TorchEuler:
    def __init__(self,provider,device):
        import torch
        self.t=torch;self.dev=device;self.n=provider.sim.c.n;self.L=provider.L
        self.k=torch.stack([torch.as_tensor(np.broadcast_to(z,(self.n,)*3).copy(),device=device,dtype=torch.float64) for z in provider.sim.k],dim=-1)
        self.k2safe=torch.as_tensor(np.array(provider.sim.k2safe),device=device,dtype=torch.float64)
        self.mask=torch.as_tensor(np.array(provider.sim.mask),device=device,dtype=torch.float64)
        self.initial=torch.as_tensor(np.array(provider.initial_hat),device=device,dtype=torch.complex128)
        self.initial=self.proj(self.initial)
        self.origin=-self.L/2+provider.dx/2
        self.dx=provider.dx
        self.track0=torch.as_tensor(np.asarray(provider.marker_curve)[np.floor(np.arange(64)*len(provider.marker_curve)/64).astype(int)],device=device,dtype=torch.float64)
    def proj(self,u):
        s=self.t.sum(self.k*u,dim=-1)/self.k2safe
        x=(u-self.k*s[...,None])*self.mask[...,None]
        x[0,0,0,:]=0
        return x
    def irfft(self,u):return self.t.fft.ifftn(u,dim=(0,1,2)).real
    def rhs(self,u):
        t=self.t;u=self.proj(u)
        curl=1j*t.stack((self.k[...,1]*u[...,2]-self.k[...,2]*u[...,1],
                          self.k[...,2]*u[...,0]-self.k[...,0]*u[...,2],
                          self.k[...,0]*u[...,1]-self.k[...,1]*u[...,0]),dim=-1)
        vel=self.irfft(u);om=self.irfft(curl)
        return self.proj(t.fft.fftn(t.cross(vel,om,dim=-1),dim=(0,1,2)))
    def interp(self,u,x):
        t=self.t;vel=self.irfft(u);g=(x-self.origin)/self.dx
        lo=t.floor(g).to(t.int64);frac=g-lo.to(t.float64)
        result=t.zeros_like(x)
        for i in (0,1):
            for j in (0,1):
                for k in (0,1):
                    ii=(lo[:,0]+i)%self.n;jj=(lo[:,1]+j)%self.n;kk=(lo[:,2]+k)%self.n
                    w=(frac[:,0] if i else 1-frac[:,0])*(frac[:,1] if j else 1-frac[:,1])*(frac[:,2] if k else 1-frac[:,2])
                    result=result+w[:,None]*vel[ii,jj,kk]
        return result
    def step(self,u,x,dt):
        k1=self.rhs(u);v1=self.interp(u,x)
        u2=self.proj(u+dt/2*k1);x2=x+dt/2*v1
        k2=self.rhs(u2);v2=self.interp(u2,x2)
        u3=self.proj(u+dt/2*k2);x3=x+dt/2*v2
        k3=self.rhs(u3);v3=self.interp(u3,x3)
        u4=self.proj(u+dt*k3);x4=x+dt*v3
        k4=self.rhs(u4);v4=self.interp(u4,x4)
        return self.proj(u+dt*(k1+2*k2+2*k3+k4)/6),x+dt*(v1+2*v2+2*v3+v4)/6

def run_gpu_against(root, *, n=32,dt=0.0005,final_time=0.002,
                    preferred='auto',memory_cap_gib=8.0,core_factor=1.0):
    """Matched-grid independent dynamics; returns parity diagnostic and factual device receipt."""
    import torch
    if estimated_memory_gib(n)>memory_cap_gib:raise MemoryError('GPU_MEMORY_PREFLIGHT_BLOCKED')
    source=check_source('a075',__import__('pathlib').Path(root))
    dev,kind,name=detect_device(preferred)
    a=Adapter('a075',root,n,a075_geometry='ruban',a075_core=0.42,core_factor=core_factor)
    u=np.array(a.initial_hat,copy=True)
    idx=np.floor(np.arange(64)*len(a.marker_curve)/64).astype(int)
    x=np.asarray(a.marker_curve,dtype=np.float64)[idx].copy()
    gpu=TorchEuler(a,dev)
    # Hard requirement: verify FP64 and complex128 FFTs on actual device, before recording execution.
    try:
        test=torch.fft.fftn(torch.ones((4,4,4),device=dev,dtype=torch.complex128))
        if test.dtype!=torch.complex128:raise RuntimeError('UNEXPECTED_GPU_FFT_PRECISION')
        if kind=='cuda':torch.cuda.synchronize()
        else:torch.xpu.synchronize()
    except Exception as exc:
        raise RuntimeError(f'GPU_NATIVE_FP64_FFT_UNSUPPORTED: {exc}') from exc
    ug=gpu.initial; xg=gpu.track0.clone();steps=math.ceil(final_time/dt);dt_actual=final_time/steps
    for _ in range(steps):
        u,x=rk4_step(a,u,x,dt_actual)
        ug,xg=gpu.step(ug,xg,dt_actual)
    if kind=='cuda':torch.cuda.synchronize()
    else:torch.xpu.synchronize()
    gpu_u=ug.detach().cpu().numpy();gpu_x=xg.detach().cpu().numpy()
    err=float(np.linalg.norm(gpu_u-u)/max(np.linalg.norm(u),1e-30))
    marker=float(np.sqrt(np.mean(np.sum((gpu_x-x)**2,axis=1)))/(77/500))
    return {'schema':'SST-A082-GPU-EULER-PARITY-2','executed':True,'device_kind':kind,'device_name':name,
            'torch_version':torch.__version__,'device':str(dev),'precision':'FP64/complex128',
            'n':n,'dt_actual_code':dt_actual,'final_time_code':final_time,'steps':steps,
            'relative_fourier_field_l2_error':err,'relative_marker_rms_over_0.154':marker,
            'parity_tolerance_field':1e-8,'parity_tolerance_markers':1e-7,
            'parity_screen_met':bool(err<1e-8 and marker<1e-7),
            'physics_validation':'ONLY_MATCHED_GRID_NUMERICS_NOT_SPATIAL_CONVERGENCE',
            'source_hashes':source,'seed_sha256':a.seed_sha}
