"""Run full nonlinear 3D Euler base + exact tangent linear Euler, for one initial mode.
The background enters the SAME velocity field (genuine backreaction, no imposed field).
No test here asserts eigenmode without relative-equilibrium/Floquet certification.
"""
from __future__ import annotations
import argparse,csv,datetime,hashlib,json,os,sys,time
from pathlib import Path
import numpy as np
from .geometry import centerline_vorticity,background_velocity,curve_properties
from .cpu import EulerCPU
from .metrics import extract_spectral_feature,scientific_verdict
from .provenance import inspect_upstream

def top_dir():return Path(__file__).resolve().parents[2]
def clean(x):
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [clean(v) for v in x]
    if isinstance(x,np.generic):return x.item()
    if isinstance(x,np.ndarray):return x.tolist()
    return x

def simulate(cfg,backend='cpu',device='cuda',precision='fp32',upstream=None,a075=None,required=False, output=None):
    N=int(cfg['N']);L=float(cfg['L']);core=float(cfg['core_radius'])
    b=float(cfg.get('B0',77/500));R=float(cfg.get('R0',1.))
    gamma=float(cfg.get('Gamma',2*np.pi));eps=float(cfg.get('epsilon',0.015))
    T=float(cfg['final_time']);dt=float(cfg['dt']);
    if N%2 or N<16 or L<=0 or core<=0 or eps<=0 or dt<=0 or T<=0:raise ValueError('bad config')
    # Never infer physical tube topology from a Gaussian smoothing radius.
    cells=core*N/L;eff=2*cells/3;bcells=b*N/L;beff=2*bcells/3
    q_res=eff>=4 and beff>=4 and core < b
    if cfg.get('mode')=='qualification' and not q_res:raise RuntimeError('GEOMETRY_GATE_FAILED: need >=4 effective spectral cells for core and B0, core < B0')
    # Preflight memory BEFORE allocating O(N^3) velocity/FFT arrays. Conservative
    # upstream source planning heuristic 960 B/cell plus 35 percent overhead.
    estimated_peak_bytes=int(N**3*960*1.35)
    maximum=cfg.get('max_peak_bytes',12*2**30)
    if estimated_peak_bytes>maximum and not cfg.get('confirm_memory',False):
        raise RuntimeError(f'MEMORY_PREFLIGHT_FAIL: estimated {estimated_peak_bytes/2**30:.2f} GiB > cap {maximum/2**30:.2f} GiB; set confirm_memory=true ONLY after machine RAM/VRAM check')
    manifest=top_dir()/'upstream'/'EulerTrajectoryResolutionGenerator_v0.4.0_SOURCE_FILE_MANIFEST.json'
    provenance=inspect_upstream(manifest,upstream,a075,required=(required or cfg.get('mode')=='qualification'))
    if backend=='cpu':s=EulerCPU(N,L)
    elif backend=='gpu':
        from .gpu import EulerGPU
        s=EulerGPU(N,L,device,precision)
    else:raise ValueError('backend cpu|gpu')
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    t0=time.monotonic()
    bg=cfg.get('background',{})
    velocity_bg=background_velocity(N,L,bg.get('shear_amplitude',0.),
                                    int(bg.get('turns',1)),tuple(bg.get('uniform',[0,0,0])))
    base_w=centerline_vorticity(N,L,core,gamma,b,R)
    wp=centerline_vorticity(N,L,core,gamma,b,R,eps,int(cfg.get('mode_number',2)),0)
    wm=centerline_vorticity(N,L,core,gamma,b,R,-eps,int(cfg.get('mode_number',2)),0)
    if backend=='gpu':
        u=s.project(s.from_vorticity(s.array(base_w))+s.array(velocity_bg))
        pert=s.project((s.from_vorticity(s.array(wp))-s.from_vorticity(s.array(wm)))/(2*eps))
    else:
        u=s.project(s.from_vorticity(base_w)+velocity_bg)
        pert=s.project((s.from_vorticity(wp)-s.from_vorticity(wm))/(2*eps))
    del base_w,wp,wm,velocity_bg
    def dot(v1,v2):
        z=(v1*v2).sum()
        return float(z.item() if backend=='gpu' else z)
    norm0=dot(pert,pert)
    if not np.isfinite(norm0) or norm0<=1e-18:raise RuntimeError('PERTURBATION_NORM_ZERO')
    energy0=s.energy(u)
    H0=s.helicity(u)
    if backend=='cpu' and cfg.get('exploratory_mkg',False):
        from .modal_response import diagnostic_mkg,exploratory_xi
        d=diagnostic_mkg(s,u,exploratory_xi(s,u,core),rho=float(cfg.get('rho_f',1.)))
        (out/'MKG_EXPLORATORY_NOT_SAME_MODE.json').write_text(json.dumps(d,indent=2),encoding='utf-8')
    relative=s.fit_translation_residual(u)
    nsteps=int(round(T/dt))
    if nsteps<1:raise ValueError('at least one time step required')
    if abs(nsteps*dt-T)>1e-9:raise ValueError('final time must be an integer multiple of dt')
    stride=int(cfg.get('sample_every',1))
    rows=[]
    for step in range(nsteps+1):
        if step%stride==0 or step==nsteps:
            e=s.energy(u);h=s.helicity(u)
            n=dot(pert,pert)
            projection=dot(pert,pert0)/norm0 if step else 1.
            rows.append({'t':round(step*dt,12),'projection':projection,
             'perturbation_norm_ratio':float(np.sqrt(n/norm0)),
             'energy_relative_drift':float((e-energy0)/max(abs(energy0),1e-30)),
             'helicity_relative_drift':float((h-H0)/max(abs(H0),1e-22)),
             'div_rms':s.div_rms(u)})
        if step==nsteps:break
        if step==0:pert0=pert.clone() if backend=='gpu' else pert.copy()
        if step==0:
            speed=np.max(np.abs(s.host(u))) if backend=='gpu' else np.max(np.abs(u))
            cfl=speed*dt/(L/N)
            if cfl>cfg.get('cfl_limit',0.20):raise RuntimeError(f'CFL_GATE_FAIL: {cfl:.3f}')
        u,pert=s.joint_step(u,pert,dt)
    # The initial perturbation remains fixed as the reference; no mean removal is attempted.
    peak=extract_spectral_feature([r['t'] for r in rows],[r['projection'] for r in rows])
    mxe=max(abs(r['energy_relative_drift']) for r in rows)
    mxdiv=max(r['div_rms'] for r in rows)
    thresh=cfg.get('numerics',{'energy_tol':0.005,'div_rms_tol':1e-6})
    conservation_pass=mxe<thresh['energy_tol'] and mxdiv<thresh['div_rms_tol']
    result={'schema':'SST-TCM-RUN-1','version':'v0.1.0',
      'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'configuration':cfg,
      'backend':s.name,'executed_on_real_gpu':backend=='gpu',
      'one_field_euler_evolved':True,
      'full_backreaction_meaning':'background and filament are initialized as ONE divergence-free Euler velocity and jointly evolved',
      'provenance':provenance,
      'resolution':{'N':N,'L':L,'dx':L/N,'planning_memory_gib':estimated_peak_bytes/(2**30),'core_cells':cells,'core_effective_cells_2over3':eff,
                    'B0_cells':bcells,'B0_effective_cells_2over3':beff,'preflight_qualified':q_res,
                    'note':'Gaussian mollifier is not hard-wall core; knot topology not certified'},
      'stationarity_translation_only':relative,'spectrum':peak,
      'numerical_gates':{'max_energy_relative_drift':mxe,'max_divergence_rms':mxdiv,
                          'conservation_pass':conservation_pass},
      'runtime_seconds':time.monotonic()-t0}
    result['scientific_gates']=scientific_verdict(result,cfg.get('mode')=='qualification')
    (out/'run.json').write_text(json.dumps(clean(result),indent=2,ensure_ascii=False),encoding='utf-8')
    with open(out/'timeseries.csv','w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return result

def main():
  p=argparse.ArgumentParser();p.add_argument('--config',required=True)
  p.add_argument('--output',required=True);p.add_argument('--backend',choices=['cpu','gpu'],default='cpu')
  p.add_argument('--device',choices=['cuda','xpu'],default='cuda');p.add_argument('--precision',choices=['fp32','fp64'],default='fp32')
  p.add_argument('--upstream-root');p.add_argument('--a075-root');p.add_argument('--require-upstream',action='store_true')
  a=p.parse_args()
  cfg=json.loads(Path(a.config).read_text(encoding='utf-8'))
  result=simulate(cfg,a.backend,a.device,a.precision,a.upstream_root,a.a075_root,a.require_upstream,a.output)
  print(json.dumps({'output':a.output,'backend':result['backend'],'gates':result['scientific_gates'],'spectrum':result['spectrum']},indent=2))
if __name__=='__main__':main()
