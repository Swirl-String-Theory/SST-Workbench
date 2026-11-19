"""A080 v0.3.6 device-resident Euler GPU precision lanes.

- Intel XPU/DD32: dedicated PyTorch binary32x2 *including explicit compensated
  complex radix-2 butterflies* and RK4. New experimental numerical lane.
  This is NOT the framework's native SYCL worker and never claims that identity.
- NVIDIA CUDA/FP64: native IEEE binary64 tensor kernels + complex128 FFT and RK4
  using the established A080 PyTorch pseudo-spectral solver, no CPU fallback.

Neither lane is counted as a native worker in the Framework's frozen execution
contract; only the original in-framework FP32 GPU science is admitted by that
contract. We keep distinct signed evidence and reject device mismatches.
"""
from __future__ import annotations
import hashlib,json,math,time,platform
from pathlib import Path
import numpy as np
from experiment.growth_fit_v037 import fit_growth, CONTRACT_SHA256, schedule_dt, normalize_observation_time
from experiment.dd32_torch import DS,CDS,DD32Euler
from experiment.euler_gpu import TorchEuler,require_gpu


def config_hash(cfg):return hashlib.sha256(json.dumps(cfg,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def initial_components(cfg, torch, device, dtype, *, dd32=False):
    from experiment.euler_twist import EulerFFT,base_components,perturbation
    N=int(cfg['N']);box=float(cfg['box']);ef=EulerFFT(N,box)
    chirality=cfg.get('chirality','original')
    u0,u1,geo=base_components(ef,int(cfg['p']),int(cfg['q']),float(cfg['b']),float(cfg['core']),int(cfg['samples']),chirality=chirality)
    kick=perturbation(ef,cfg.get('perturbation_mode','k1'),chirality=chirality)*float(cfg['epsilon'])
    def transfer(u):
        if dd32:
            # CPU-side float64 splitting into float32 pairs; no FP64 operations on Arc.
            return [DS.make(torch.from_numpy(np.ascontiguousarray(u[...,j])),torch,device) for j in range(3)]
        return [torch.as_tensor(np.ascontiguousarray(u[...,j]),device=device,dtype=dtype) for j in range(3)]
    # The input geometry/fields are constructed on CPU and explicitly transferred.
    return transfer(u0),transfer(u1),transfer(kick),geo

def _run_case_dd(s,base,kick,n,cfg):
    ref=s.proj([s.fft(CDS.real(x)) for x in base])
    kickhat=s.proj([s.fft(CDS.real(x)) for x in kick])
    pert=s.proj([ref[j]+kickhat[j] for j in range(3)])
    first=s.stats(ref)
    times=[];distances=[];t=0.;steps=0
    for step in range(int(cfg['steps_cap'])+1):
        times.append(t);distances.append(s.dist(ref,pert))
        if t>=float(cfg['t_end'])-1e-13:break
        u_max=max(s.stats(ref,True)['u_max'],s.stats(pert,True)['u_max'])
        dt=schedule_dt(t,min(float(cfg['dt_max']),float(cfg['cfl'])*s.dx/max(u_max,1e-10),float(cfg['t_end'])-t),float(cfg['t_end']))
        if dt<1e-12 or not math.isfinite(dt):raise RuntimeError('DD32 timestep underflow')
        ref=s.step(ref,dt);pert=s.step(pert,dt);t=normalize_observation_time(t+dt,float(cfg['t_end']));steps+=1
        if steps%10==0:print(f'[A080][XPU DD32] n={n} step={steps} t={t:.7g}/{cfg["t_end"]}',flush=True)
    else:raise RuntimeError('DD32 steps_cap exceeded')
    last=s.stats(ref)
    row={'n':n,'t_end':t,'steps':steps,'times':times,'distance':distances,
         'separation_initial':distances[0],'separation_final':distances[-1],
         'energy_drift_relative':(last['kinetic_energy']-first['kinetic_energy'])/max(first['kinetic_energy'],1e-30),
         'helicity_drift_relative':(last['helicity']-first['helicity'])/max(abs(first['helicity']),1e-10),
         'invariants_initial':first,'invariants_final':last,'time_step_mean':t/max(steps,1)}
    row['fit']=fit_growth(times,distances,t_end=float(cfg['t_end']))
    return row

def _run_case_cuda(s,base,kick,n,cfg):
    t=0.;steps=0;u=s.proj(s.fft(s.torch.stack(base,dim=0)));delta=s.proj(s.fft(s.torch.stack(kick,dim=0)))
    p=s.proj(u+delta);first=s.stats(u)
    times=[];distances=[]
    for step in range(int(cfg['steps_cap'])+1):
        times.append(t);distances.append(s.dist(u,p))
        if t>=float(cfg['t_end'])-1e-13:break
        umax=max(s.stats(u,True)['u_max'],s.stats(p,True)['u_max'])
        dt=schedule_dt(t,min(float(cfg['dt_max']),float(cfg['cfl'])*s.dx/max(umax,1e-10),float(cfg['t_end'])-t),float(cfg['t_end']))
        if dt<1e-12 or not math.isfinite(dt):raise RuntimeError('CUDA FP64 timestep underflow')
        u=s.step(u,dt);p=s.step(p,dt);t=normalize_observation_time(t+dt,float(cfg['t_end']));steps+=1
        if steps%10==0:print(f'[A080][CUDA FP64] n={n} step={steps} t={t:.7g}/{cfg["t_end"]}',flush=True)
        if not s.torch.isfinite(u).all().item() or not s.torch.isfinite(p).all().item():raise FloatingPointError('CUDA FP64 nonfinite state')
    else:raise RuntimeError('CUDA FP64 steps_cap exceeded')
    last=s.stats(u)
    row={'n':n,'t_end':t,'steps':steps,'times':times,'distance':distances,
         'separation_initial':distances[0],'separation_final':distances[-1],
         'energy_drift_relative':(last['kinetic_energy']-first['kinetic_energy'])/max(first['kinetic_energy'],1e-30),
         'helicity_drift_relative':(last['helicity']-first['helicity'])/max(abs(first['helicity']),1e-10),
         'invariants_initial':first,'invariants_final':last,'time_step_mean':t/max(steps,1)}
    row['fit']=fit_growth(times,distances,t_end=float(cfg['t_end']))
    return row


def execute_precision_lane(cfg, provider, precision, *, case_dir=None):
    if (provider,precision) not in (('intel','dd32'),('cuda','float64')):
        raise ValueError('Permitted pairs: intel/dd32 or cuda/float64, never silent fallback')
    import torch
    torch,dev,name,sync=require_gpu(provider)
    if provider=='cuda':
        # CUDA binary64 support must be tested on the real device, not inferred
        # from a successful float32 preflight or a device display name.
        if torch.cuda.get_device_capability(0) < (6,0):raise RuntimeError('CUDA compute capability below 6.0')
        probe=torch.fft.fftn(torch.ones((8,8,8),device=dev,dtype=torch.float64))
        sync()
        if probe.dtype!=torch.complex128 or probe.device.type!='cuda' or abs(probe[0,0,0].real.item()-512.)>1e-10:
            raise RuntimeError('CUDA_FP64_FFT_DEVICE_PROBE_FAILED')
    N=int(cfg['N']);ns=list(map(int,cfg['n_values']))
    if not ns or len(ns)!=len(set(ns)) or 0 not in ns or any(abs(n)>3 for n in ns):
        raise ValueError('must have unique preregistered twists including 0')
    if N<16 or N&(N-1):raise ValueError('N >=16 must be power of two')
    if case_dir is not None:
        case_dir=Path(case_dir);case_dir.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    with torch.no_grad():
        dtype=torch.float64 if precision=='float64' else torch.float64
        a,b,kick,geo=initial_components(cfg,torch,dev,dtype,dd32=(precision=='dd32'))
        if precision=='dd32':
            s=DD32Euler(N,float(cfg['box']),torch,dev)
            aa=a;bb=b;kk=kick
        else:s=TorchEuler(N,float(cfg['box']),torch,dev,dtype=torch.float64)
        results=[]
        for n in ns:
            print(f'[A080][{provider.upper()} {precision}] START n={n}',flush=True)
            if precision=='dd32':
                field=[aa[j]+bb[j]*n for j in range(3)]
                row=_run_case_dd(s,field,kk,n,cfg)
            else:row=_run_case_cuda(s,[a[j]+n*b[j] for j in range(3)],kick,n,cfg)
            sync()
            if case_dir is not None:
                f=case_dir/f'n_{n:+d}.json'
                f.write_text(json.dumps({'schema':'A080-GPU-PRECISION-CASE-1','case':row,
                    'precision':precision,'provider':provider,'scientific_status':'DIAGNOSTIC_ONLY'},indent=2,sort_keys=True)+'\n')
            results.append(row)
    sig={r['n']:r['fit']['sigma'] for r in results}
    for r in results:
        r['delta_sigma']=None if sig[r['n']] is None or sig.get(0) is None else sig[r['n']]-sig[0]
    best=min((r for r in results if r['n']!=0 and r['delta_sigma'] is not None),key=lambda r:r['delta_sigma'],default=None)
    return {'schema':'A080-PRECISION-LANE-1','executed':True,'actual_backend':'torch_xpu_dd32_research' if provider=='intel' else 'torch_cuda_fp64',
        'provider':provider,'device_type':dev.type,'device_name':name,'precision':'dd32-fp32x2' if precision=='dd32' else 'float64',
        'dd32_fft':'manual_compensated_radix2_no_torch_fft' if precision=='dd32' else None,
        'fft_dtype':'dd32_complex_pairs' if precision=='dd32' else 'complex128',
        'gpu_role':'full_Euler_FFT_projection_RK4','host_role':'analytic_geometry_preprocessing_and_scalar_diagnostics',
        'authoritative_framework_native_worker':False,'physical_final_time':cfg['t_end'],
        'config_sha256':config_hash(cfg),'torch_version':str(torch.__version__),
        'results':results,'geometry':geo,'best_n_diagnostic':best['n'] if best else None,
        'elapsed_seconds':time.perf_counter()-started,'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY',
        'framework_execution_contract':'SEPARATE_SCIENCE_LANE_NOT_NATIVE_WORKER_ATTESTED',
        'growth_fit_contract_sha256':CONTRACT_SHA256}
