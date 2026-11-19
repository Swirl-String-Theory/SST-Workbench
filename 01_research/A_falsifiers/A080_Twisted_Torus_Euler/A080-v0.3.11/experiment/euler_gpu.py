"""A080 v0.3.3: actual PyTorch accelerator-resident pseudo-spectral Euler trajectory.

Explicit authority:
  Intel XPU: torch.float32/complex64 -> SCREENING_ONLY (not native DD32).
  CUDA: torch.float32/complex64 -> SCREENING_ONLY with this framework policy.
No CPU fallback and no device emulation can produce GPU execution evidence.
C++ FP64 remains the scientific reference. This is a distinct time-integrator,
but the analytic parameterization is shared; it is not independent physical evidence.
"""
from __future__ import annotations
import math
import json
import hashlib
from pathlib import Path
import numpy as np
from experiment.growth_fit_v037 import fit_growth,schedule_dt,normalize_observation_time


def require_gpu(provider: str):
    import torch
    if provider == 'intel':
        if not hasattr(torch,'xpu') or not torch.xpu.is_available():
            raise RuntimeError('REQUIRED_INTEL_XPU_DEVICE_UNAVAILABLE; no CPU fallback')
        device=torch.device('xpu:0')
        name=str(torch.xpu.get_device_name(0))
        sync=torch.xpu.synchronize
    elif provider == 'cuda':
        if not torch.cuda.is_available():
            raise RuntimeError('REQUIRED_CUDA_DEVICE_UNAVAILABLE; no CPU fallback')
        device=torch.device('cuda:0')
        name=str(torch.cuda.get_device_name(0))
        sync=torch.cuda.synchronize
    else:
        raise ValueError('provider must be intel or cuda')
    test=torch.fft.fftn(torch.ones((8,8,8),device=device,dtype=torch.float32))
    sync()
    if test.device.type != device.type or abs(float(test[0,0,0].real.item())-512)>0.02:
        raise RuntimeError('DEVICE_FFT_NOT_EXECUTED_ON_REQUESTED_ACCELERATOR')
    return torch,device,name,sync


class TorchEuler:
    """Vector component axis first, [3,N,N,N], complex64 Fourier states."""
    def __init__(self,N,box,torch,device,dtype=None):
        if N<8 or N & (N-1): raise ValueError('GPU reference requires power of 2 N>=8')
        self.torch=torch;self.dev=device;self.N=N;self.Q=N**3;self.box=box;self.dx=box/N
        self.dtype=dtype or torch.float32
        self.complex_dtype=torch.complex64 if self.dtype==torch.float32 else torch.complex128
        ix=torch.fft.fftfreq(N,d=box/N,device=device,dtype=self.dtype)*(2*math.pi)
        freq=torch.fft.fftfreq(N,device=device,dtype=self.dtype)*N
        kx,ky,kz=torch.meshgrid(ix,ix,ix,indexing='ij')
        self.K=torch.stack([kx,ky,kz],dim=0)
        self.invK2=torch.where((sq:=torch.sum(self.K*self.K,dim=0))>0,1./torch.where(sq>0,sq,1),0.)
        mask=(torch.abs(freq)<N/3.)
        self.mask=mask[:,None,None]&mask[None,:,None]&mask[None,None,:]
        self.i=1j
    def fft(self,x):return self.torch.fft.fftn(x,dim=(-3,-2,-1))
    def ifft(self,x):return self.torch.fft.ifftn(x,dim=(-3,-2,-1)).real
    def proj(self,uh):
        uh=uh*self.mask.unsqueeze(0)
        longitudinal=self.torch.sum(self.K*uh,dim=0)*self.invK2
        return (uh-self.K*longitudinal.unsqueeze(0))*self.mask.unsqueeze(0)
    def curl(self,uh):
        k=self.K;return self.torch.stack([
            self.i*(k[1]*uh[2]-k[2]*uh[1]),
            self.i*(k[2]*uh[0]-k[0]*uh[2]),
            self.i*(k[0]*uh[1]-k[1]*uh[0])],dim=0)
    def cross(self,a,b):
        return self.torch.stack([a[1]*b[2]-a[2]*b[1],
                                 a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],dim=0)
    def rhs(self,uh):
        uh=self.proj(uh)
        u=self.ifft(uh);w=self.ifft(self.curl(uh))
        return self.proj(self.fft(self.cross(u,w)))
    def step(self,uh,dt):
        k1=self.rhs(uh)
        k2=self.rhs(uh+0.5*dt*k1)
        k3=self.rhs(uh+0.5*dt*k2)
        k4=self.rhs(uh+dt*k3)
        return self.proj(uh+dt*(k1+2*k2+2*k3+k4)/6.0)
    def stats(self,uh,need_max=False):
        t=self.torch;v=uh;curl=self.curl(v)
        scale=self.box**3/(self.Q*self.Q)
        E=float((0.5*scale*t.sum(t.abs(v)**2)).item())
        H=float((scale*t.real(t.sum(t.conj(v)*curl))).item())
        div=float((t.sqrt(t.sum(t.abs(self.i*t.sum(self.K*v,dim=0))**2))/self.Q).item())
        mx=None
        if need_max:
            u=self.ifft(v)
            mx=float(t.sqrt(t.sum(u*u,dim=0)).amax().item())
        return {'kinetic_energy':E,'helicity':H,'divergence_l2':div,'u_max':mx}
    def dist(self,a,b):
        # Same Parseval normalization as native C++: sqrt(sum |uh-vh|^2)/Q.
        return float((self.torch.linalg.vector_norm(a-b)/self.Q).item())


def make_initial(cfg,torch,device):
    """CPU geometric admission/preprocessing, then GPU FFT and all Euler steps.

    The CPU-only geometric construction is deliberately not called a GPU solver.
    """
    from experiment.euler_twist import EulerFFT,base_components,perturbation
    N=int(cfg['N']);box=float(cfg['box']);
    ef=EulerFFT(N,box)
    u0,u1,geometry=base_components(ef,int(cfg['p']),int(cfg['q']),float(cfg['b']),float(cfg['core']),int(cfg['samples']))
    p=perturbation(ef,cfg.get('perturbation_mode','k1'))
    # Keep CPU samples as float32 for Intel Arc, with explicit evidence of cast.
    def xfer(a):
        return torch.from_numpy(np.ascontiguousarray(np.moveaxis(a,-1,0))).to(device=device,dtype=torch.float32)
    a=xfer(u0); b=xfer(u1); k=xfer(p)*float(cfg['epsilon'])
    del u0,u1,p,ef
    return a,b,k,geometry


def run_case(s,base,kick,n,cfg,*,case_hook=None):
    t=0.0; t_end=float(cfg['t_end']);dt_max=float(cfg['dt_max']);cfl=float(cfg['cfl']);cap=int(cfg['steps_cap'])
    uh=s.proj(s.fft(base));ph=s.proj(uh+s.fft(kick))
    first=s.stats(uh)
    times=[];distances=[];steps=0
    for step in range(cap+1):
        times.append(t);distances.append(s.dist(uh,ph))
        if t>=t_end-1e-13:break
        umax=max(s.stats(uh,True)['u_max'],s.stats(ph,True)['u_max'])
        dt=schedule_dt(t,min(dt_max,cfl*s.dx/max(umax,1.e-10),t_end-t),t_end)
        if dt<1.e-12 or not math.isfinite(dt):raise RuntimeError('GPU dt underflow')
        uh=s.step(uh,dt);ph=s.step(ph,dt);t=normalize_observation_time(t+dt,t_end);steps+=1
        if step%10==9:
            print(f'[A080][GPU:{s.dev.type}] n={n} step={steps} t={t:.8g}/{t_end}',flush=True)
        if not s.torch.isfinite(uh).all().item() or not s.torch.isfinite(ph).all().item():
            raise FloatingPointError('GPU Euler state nonfinite')
    else:raise RuntimeError('GPU steps_cap exceeded')
    last=s.stats(uh)
    result={'n':int(n),'t_end':t,'steps':steps,'times':times,'distance':distances,
        'separation_initial':distances[0],'separation_final':distances[-1],
        'separation_factor':distances[-1]/distances[0],
        'energy_drift_relative':(last['kinetic_energy']-first['kinetic_energy'])/max(first['kinetic_energy'],1e-30),
        'helicity_drift_relative':(last['helicity']-first['helicity'])/max(abs(first['helicity']),1e-10),
        'invariants_initial':first,'invariants_final':last,
        'time_step_mean':t/max(1,steps)}
    result['fit']=fit_growth(times,distances,t_end=t_end)
    return result


def execute_gpu(cfg,provider='intel',*,case_dir=None):
    import torch
    t,device,name,sync=require_gpu(provider)
    if int(cfg['N'])<8 or (int(cfg['N'])&(int(cfg['N'])-1)):
        raise ValueError('N must be power of 2')
    ns=list(map(int,cfg['n_values']))
    if len(set(ns))!=len(ns) or 0 not in ns or any(not -3<=v<=3 for v in ns):
        raise ValueError('Preregistered distinct integer twists including zero required')
    if float(cfg['epsilon'])<=0: raise ValueError('positive perturbation required')
    with t.no_grad():
        a,b,k,geometry=make_initial(cfg,t,device)
        s=TorchEuler(int(cfg['N']),float(cfg['box']),t,device)
        results=[]
        case_dir=Path(case_dir) if case_dir is not None else None
        if case_dir is not None: case_dir.mkdir(parents=True,exist_ok=False)
        for n in ns:
            print(f'[A080][GPU:{device.type}] START n={n}',flush=True)
            row=run_case(s,a+float(n)*b,k,n,cfg)
            sync()
            if case_dir is not None:
                filename=case_dir/f'n_{n:+d}.json'
                filename.write_text(json.dumps({'schema':'A080-GPU-PARTIAL-CASE-1','case':row,
                    'status':'SCREENING_ONLY'},sort_keys=True,indent=2)+'\n',encoding='utf8')
            results.append(row)
        baseline=next(row['fit']['sigma'] for row in results if row['n']==0)
        for row in results:
            z=row['fit']['sigma'];row['delta_sigma']=z-baseline if z is not None and baseline is not None else None
        candidates=[row for row in results if row['n']!=0 and row['delta_sigma'] is not None]
        best=min(candidates,key=lambda row:row['delta_sigma']) if candidates else None
        return {'schema':'A080-GPU-EULER-SCREENING-1','backend':'torch_'+device.type,
            'precision':'float32','device_type':device.type,'device_name':name,'torch_version':str(t.__version__),
            'device_actual_trajectories':True,'cpu_role':'geometry_and_initial_field_only',
            'gpu_role':'3d_fft_projection_rk4_time_integration',
            'geometry':geometry,'results':results,'run_config':cfg,
            'discovery':{'min_delta_sigma':best['delta_sigma'] if best else None,
                         'best_n_diagnostic':best['n'] if best else None},
            'scientific_status':'UNRESOLVED_GPU_FP32_SCREENING_ONLY'}


def cpu_operator_diagnostic(N=8,box=5.0):
    """Unit-test math on CPU only. Must never be counted as GPU science."""
    import torch
    s=TorchEuler(N,box,torch,torch.device('cpu'),dtype=torch.float64)
    a=torch.randn((3,N,N,N),dtype=torch.float64)*0.01
    b=s.proj(s.fft(a));c=s.step(b,0.001)
    return {'max_divergence_fourier':float(torch.max(torch.abs(torch.sum(s.K*c,dim=0))).item()),
            'device':'cpu','scientific_execution':False,'energy':s.stats(c)['kinetic_energy']}
