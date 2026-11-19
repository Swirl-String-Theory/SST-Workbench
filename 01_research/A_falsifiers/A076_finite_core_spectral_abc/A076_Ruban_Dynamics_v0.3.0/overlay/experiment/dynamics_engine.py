"""A076-v0.3.0 Ruban T(2,3) dynamics with independent CPU/GPU implementations.

Dimensionless *filament closure* only (not a certified 3-D Euler material core).
The seed is a provenance-pinned A007 1024-vertex reconstruction, not E010.
"""
from __future__ import annotations
import hashlib, json, math, time
from pathlib import Path
import numpy as np

GAMMA=2*math.pi
DELTA=0.05
LAMBDA=1.4+0.5*math.log(200.)
REFERENCE_B0=77/500
SEED_SHA='e326ac25afb23a30ef0e70a2bb9f530958c8efd8dab1feca8e5aa30a5ae0c632'
PRIOR_SHA='b9733a47825bc0efaeefe0f2a4ba2efd58299d89da08e21d1788b8034c2292ba'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def sha_obj(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def load_seed(root):
    root=Path(root);seed=root/'input'/'A007_T23_B0154_PAPER_ORIENTATION_N1024.xyz'
    manifest=root/'input'/'A007_UPSTREAM_GEOMETRY_MANIFEST.json'
    expected=json.loads((root/'input'/'DYNAMICS_INPUT_PIN.json').read_text())
    if expected.get('source_sha256')!=SEED_SHA or sha(seed)!=SEED_SHA:
        raise RuntimeError('A007 SOURCE SEED HASH MISMATCH; scientific run refused')
    if sha(manifest)!=expected['upstream_manifest_sha256']:
        raise RuntimeError('A007 upstream geometry metadata changed')
    metadata=json.loads(manifest.read_text())
    if metadata['generated_seeds']['3_1_T23_Ruban_B0154_paper_orientation.xyz']['sha256']!=SEED_SHA:
        raise RuntimeError('A007 original geometric hash not verified')
    if metadata['target_geometry']['B0']!=REFERENCE_B0 or metadata['target_geometry']['R0']!=78:
        raise RuntimeError('A007 geometry parameter does not match frozen metadata')
    raw=np.loadtxt(seed,dtype=np.float64)
    if raw.shape!=(1024,3) or not np.isfinite(raw).all():
        raise ValueError('Expected exactly 1024 finite XYZ coordinates')
    p=raw/78.0 # known dimensionless coordinate transform; preserve original phase ordering
    # Validate characteristic torus; no hidden spatial resampling or target fitting.
    xy=np.hypot(p[:,0],p[:,1]);minor=np.sqrt((xy-1)**2+p[:,2]**2)
    if np.max(np.abs(minor-REFERENCE_B0))>1e-9:
        raise ValueError('A007 torus radius invariant fails')
    return p,{'seed_sha256':sha(seed),'manifest_sha256':sha(manifest),'n':1024,
              'source':'A007 original 1024-point Ruban 77/500 paper orientation',
              'coordinate_scale':1/78,'B0':REFERENCE_B0,'atlas_E010_verified':False,
              'physical_time_unit':'dimensionless Ruban model time'}

def decimate(p,n):
    if n<32 or len(p)%n:raise ValueError('Only exact vertex subsetting from 1024 is allowed; n must divide 1024')
    return np.ascontiguousarray(p[::len(p)//n],dtype=np.float64)

def velocity_np(p,gamma=GAMMA,delta=DELTA,lam=LAMBDA,batch=48):
    p=np.asarray(p,dtype=np.float64);n=len(p)
    if p.shape!=(n,3) or n<32 or delta<=0 or not np.isfinite(p).all():raise ValueError('bad filament')
    nxt=np.roll(p,-1,axis=0);dl=nxt-p;mid=.5*(p+nxt)
    v=np.empty_like(p)
    for i in range(0,n,batch):
        rr=p[i:i+batch,None,:]-mid[None,:,:]
        D=np.sum(rr*rr,axis=2)+delta**2
        v[i:i+batch]=(np.cross(dl[None,:,:],rr)/(D*np.sqrt(D))[:,:,None]).sum(axis=1)
    h=2*math.pi/n
    d1=(np.roll(p,-1,axis=0)-np.roll(p,1,axis=0))/(2*h)
    d2=(np.roll(p,-1,axis=0)-2*p+np.roll(p,1,axis=0))/(h*h)
    denom=np.linalg.norm(d1,axis=1)**3
    if np.min(denom)<1e-20:raise FloatingPointError('degenerate centerline tangent')
    v+= (lam-math.log(1/delta))*np.cross(d1,d2)/denom[:,None]
    v*=gamma/(4*math.pi)
    if not np.isfinite(v).all():raise FloatingPointError('nonfinite velocity')
    return v

def evolve_np(p,t_final,dt,*, gamma=GAMMA,delta=DELTA,lam=LAMBDA):
    nstep=round(t_final/dt)
    if nstep<1 or abs(nstep*dt-t_final)>1e-12:raise ValueError('inconsistent final time')
    x=np.array(p,dtype=np.float64,copy=True)
    for _ in range(nstep):
        f=velocity_np(x,gamma,delta,lam)
        pre=x+dt*f
        x+=.5*dt*(f+velocity_np(pre,gamma,delta,lam))
        if not np.isfinite(x).all():raise FloatingPointError('nonfinite trajectory')
    return x

def velocity_gpu_torch(x,delta,lam,gamma):
    import torch
    n=x.shape[0];nxt=torch.roll(x,-1,0);dl=nxt-x;mid=.5*(x+nxt)
    rr=x[:,None,:]-mid[None,:,:]
    D=(rr*rr).sum(-1)+float(delta)**2
    v=(torch.cross(dl[None,:,:].expand_as(rr),rr,dim=-1)/(D*torch.sqrt(D))[:,:,None]).sum(dim=1)
    h=2*math.pi/n
    d1=(torch.roll(x,-1,0)-torch.roll(x,1,0))/(2*h)
    d2=(torch.roll(x,-1,0)-2*x+torch.roll(x,1,0))/(h*h)
    den=torch.linalg.vector_norm(d1,dim=1)**3
    v=v+(lam-math.log(1/delta))*torch.cross(d1,d2,dim=-1)/den[:,None]
    return v*(gamma/(4*math.pi))

def evolve_gpu(p,t_final,dt,provider):
    import torch
    dev='xpu:0' if provider=='intel' else 'cuda:0'
    if provider=='intel':
        if not hasattr(torch,'xpu') or not torch.xpu.is_available():raise RuntimeError('Intel XPU unavailable')
    elif provider=='cuda':
        if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable')
    else:raise ValueError('Unknown GPU provider')
    steps=round(t_final/dt)
    if steps<1 or abs(steps*dt-t_final)>1e-12:raise ValueError('inconsistent final time')
    x=torch.tensor(np.ascontiguousarray(p),dtype=torch.float32,device=dev)
    for _ in range(steps):
        f=velocity_gpu_torch(x,DELTA,LAMBDA,GAMMA)
        x=x+.5*dt*(f+velocity_gpu_torch(x+dt*f,DELTA,LAMBDA,GAMMA))
    if provider=='intel':torch.xpu.synchronize()
    else:torch.cuda.synchronize()
    if x.device.type!=('xpu' if provider=='intel' else 'cuda'):raise RuntimeError('GPU returned wrong device')
    out=x.cpu().numpy().astype(np.float64)
    if not np.isfinite(out).all():raise FloatingPointError('nonfinite GPU trajectory')
    return out

def length(p):return float(np.linalg.norm(np.roll(p,-1,axis=0)-p,axis=1).sum())
def rigid_aligned_distance(reference,trial):
    """Kabsch orthogonal Procrustes: remove rigid translation and SO(3) rotation only."""
    a=np.asarray(reference);b=np.asarray(trial)
    aa=a-a.mean(axis=0);bb=b-b.mean(axis=0)
    u,_,vt=np.linalg.svd(bb.T@aa)
    fix=np.diag([1,1,np.linalg.det(u@vt)])
    rotation=u@fix@vt
    return float(np.linalg.norm(bb@rotation-aa)/max(np.linalg.norm(aa),1e-30))

def min_nonlocal_vertex_distance(p):
    n=len(p);d=p[:,None,:]-p[None,:,:]
    mat=(d*d).sum(axis=2)
    idx=np.arange(n);sep=np.abs(idx[:,None]-idx[None,:]);sep=np.minimum(sep,n-sep)
    mat[sep<=3]=np.inf
    return float(np.sqrt(np.min(mat)))

def perturb(p,amplitude,mode=5):
    t=np.roll(p,-1,axis=0)-np.roll(p,1,axis=0);t=t/np.linalg.norm(t,axis=1)[:,None]
    ex=np.array([0.,0.,1.]);norm=np.cross(t,ex[None,:]);norm/=np.linalg.norm(norm,axis=1)[:,None]
    binorm=np.cross(t,norm)
    angle=2*math.pi*np.arange(len(p))/len(p)
    return p+amplitude*(np.cos(mode*angle)[:,None]*norm+np.sin((mode+2)*angle)[:,None]*binorm)

def spatial_temporal_diagnostics(root,mode):
    p,source=load_seed(root)
    full=mode.upper() in ('FULL','CERTIFY')
    ns=[64,128,256,512] if full else [64,128]
    T=.01 if full else .002
    dt=.0005
    spatial={};sol={}
    for n in ns:
        t0=time.perf_counter();source_n=decimate(p,n)
        end=evolve_np(source_n,T,dt)
        sol[n]=end
        spatial[str(n)]={'n':n,'geometry_parent_hash':source['seed_sha256'],
            'decimation_stride':1024//n,'t_final':T,'dt':dt,
            'initial_length':length(source_n),'final_length':length(end),
            'length_fractional_change':(length(end)-length(source_n))/length(source_n),
            'initial_nonlocal_vertex_gap':min_nonlocal_vertex_distance(source_n),
            'final_nonlocal_vertex_gap':min_nonlocal_vertex_distance(end),
            'shape_drift_rigid_removed':rigid_aligned_distance(source_n,end),
            'elapsed_seconds':time.perf_counter()-t0,
            'backend':'python.float64'}
    spatial_diff={}
    for n in ns[:-1]:
        if 2*n in sol:
            e1=sol[n];e2=sol[2*n][::2]
            spatial_diff[f'{n}_{2*n}']=rigid_aligned_distance(e1,e2)
    nt=128 if full else 64
    p0=decimate(p,nt)
    dts=[.001,.0005,.00025] if full else [.001,.0005]
    temporal={};ends={}
    for hh in dts:
        result=evolve_np(p0,T,hh)
        ends[hh]=result;temporal[str(hh)]=dict(dt=hh,final_time=T,steps=round(T/hh))
    temporal_diff={}
    for hi,lo in zip(dts[:-1],dts[1:]):
        temporal_diff[f'{hi}_{lo}']=rigid_aligned_distance(ends[hi],ends[lo])
    perturb_results={}
    if full:
        base=sol[128]
        for amplitude in [1e-4,5e-4,1e-3]:
            seed=perturb(p0,amplitude)
            end=evolve_np(seed,T,dt)
            initial=rigid_aligned_distance(p0,seed)
            final=rigid_aligned_distance(base,end)
            perturb_results[str(amplitude)]={'amplitude':amplitude,'mode':5,
                'initial_rigid_removed':initial,'final_rigid_removed':final,
                'finite_time_gain':final/max(initial,1e-30),'t_final':T,
                'qualification':'short-time finite-amplitude sensitivity only'}
    # Diagnostic gate thresholds are explicitly numerical and not physics stability.
    tfine=list(temporal_diff.values())
    t_monotone=(len(tfine)>=2 and tfine[-1]<tfine[-2]) if full else False
    spatial_n=list(spatial_diff.values())
    s_monotone=(len(spatial_n)>=3 and all(b<a for a,b in zip(spatial_n[:-1],spatial_n[1:]))) if full else False
    spatial_orders=[math.log(a/b,2) for a,b in zip(spatial_n[:-1],spatial_n[1:])] if len(spatial_n)>1 else []
    spatial_asymptotic=(len(spatial_orders)>=2 and min(spatial_orders[-2:])>=1.0 and abs(spatial_orders[-1]-spatial_orders[-2])<=.25)
    return dict(schema='A076-RUBAN-DYNAMICS-v0.3.0',mode=mode.upper(),source=source,
      operator='midpoint Biot-Savart + centered-angle local induction; no reconnection or remeshing',
      coordinate_units='R0=1, Gamma=2pi; time T0=R0^2/Gamma (model normalization)',
      spatial=spatial,spatial_comparison=spatial_diff,spatial_monotone=s_monotone,spatial_orders=spatial_orders,spatial_asymptotic=spatial_asymptotic,
      temporal=temporal,temporal_comparison=temporal_diff,temporal_monotone=t_monotone,
      perturbations=perturb_results,reference_time=T,
      source_preserves_original_1024_vertex_order=True,
      core_parameter_provenance={'delta':DELTA,'xi':math.exp(-LAMBDA),'Lambda':LAMBDA,'B0':REFERENCE_B0},
      dynamics_status='SHORT_TIME_FILAMENT_CLOSURE_ONLY',
      physics_stability='UNRESOLVED',hierarchy='NOT_EVALUATED')
