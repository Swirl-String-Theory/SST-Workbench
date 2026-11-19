"""Run full nonlinear 3D Euler base + exact tangent linear Euler, for one initial mode.
The background enters the SAME velocity field (genuine backreaction, no imposed field).
No test here asserts eigenmode without relative-equilibrium/Floquet certification.
"""
from __future__ import annotations
import argparse,csv,datetime,hashlib,json,os,sys,time,subprocess
from pathlib import Path
import numpy as np
from .geometry import centerline_vorticity,background_velocity,curve_properties
from .cpu import EulerCPU
from .metrics import extract_spectral_feature,scientific_verdict
from .provenance import inspect_upstream
from .progress import Heartbeat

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
    heartbeat=Heartbeat(out,s.name,every_seconds=float(cfg.get("heartbeat_seconds",5)))
    heartbeat.emit(phase="initialization",fraction=0,force=True)
    heartbeat.start_watchdog(interval_seconds=float(cfg.get("watchdog_seconds",8)))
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
    # Build a valid fixed time grid; requested dt is an upper bound, never a demand
    # that T/dt be exactly integral.  Preserve the physical end time T.
    requested_dt=dt
    initial_speed=s.max_speed(u)
    safety=float(cfg.get('cfl_safety',0.80))
    if not (0 < safety <= 1):raise ValueError('cfl_safety must be (0,1]')
    cfl_limit=float(cfg.get('cfl_limit',0.20))
    dt_ceiling=cfl_limit*safety*(L/N)/max(initial_speed,1e-14)
    if cfg.get('auto_dt',False):
        nsteps=max(1,int(np.ceil(T/min(requested_dt,dt_ceiling))))
        dt=T/nsteps
    else:
        nsteps=int(round(T/dt))
        if nsteps<1:raise ValueError('at least one time step required')
        if abs(nsteps*dt-T)>1e-9:raise ValueError('final time must be an integer multiple of dt')
    if nsteps>int(cfg.get('max_steps',50000)):
        raise RuntimeError(f'STEPS_PREFLIGHT_FAIL {nsteps} > max_steps={cfg.get("max_steps",50000)}')
    tgrid={'requested_dt':requested_dt,'actual_dt':dt,'nsteps':nsteps,
           'initial_speed_max_magnitude':initial_speed,'initial_cfl':initial_speed*dt/(L/N),
           'auto_dt':bool(cfg.get('auto_dt',False)),'cfl_safety':safety} 
    stride=int(cfg.get('sample_every',1))
    rows=[]
    heartbeat.emit(phase='euler_tangent',fraction=0,step=0,steps=nsteps,force=True)
    for step in range(nsteps+1):
        if step%stride==0 or step==nsteps:
            e=s.energy(u);h=s.helicity(u)
            n=dot(pert,pert)
            projection=dot(pert,pert0)/norm0 if step else 1.
            if step>0 or nsteps==0:
                heartbeat.emit(phase='euler_tangent',fraction=step/nsteps,step=step,steps=nsteps,
                               cfl=s.max_speed(u)*dt/(L/N),energy_drift=(e-energy0)/max(abs(energy0),1e-30),
                               div_rms=s.div_rms(u))
            rows.append({'t':round(step*dt,12),'projection':projection,
             'perturbation_norm_ratio':float(np.sqrt(n/norm0)),
             'energy_relative_drift':float((e-energy0)/max(abs(energy0),1e-30)),
             'helicity_relative_drift':float((h-H0)/max(abs(H0),1e-22)),
             'div_rms':s.div_rms(u)})
        if step==nsteps:break
        if step==0:pert0=pert.clone() if backend=='gpu' else pert.copy()
        # Keep CFL active through the WHOLE nonlinear evolution, not just step=0.
        speed=s.max_speed(u)
        cfl=speed*dt/(L/N)
        if cfl>cfl_limit:
            raise RuntimeError(f'CFL_GATE_FAIL step={step} t={step*dt:.8g}: {cfl:.6f} > {cfl_limit:.6f}')
        u,pert=s.joint_step(u,pert,dt)
    # The initial perturbation remains fixed as the reference; no mean removal is attempted.
    peak=extract_spectral_feature([r['t'] for r in rows],[r['projection'] for r in rows])
    mxe=max(abs(r['energy_relative_drift']) for r in rows)
    mxdiv=max(r['div_rms'] for r in rows)
    thresh=cfg.get('numerics',{'energy_tol':0.005,'div_rms_tol':1e-6})
    conservation_pass=mxe<thresh['energy_tol'] and mxdiv<thresh['div_rms_tol']
    result={'schema':'SST-TCM-RUN-1','version':'v0.1.2',
      'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'configuration':cfg,
      'backend':s.name,'executed_on_real_gpu':backend=='gpu',
      'one_field_euler_evolved':True,
      'full_backreaction_meaning':'background and filament are initialized as ONE divergence-free Euler velocity and jointly evolved',
      'provenance':provenance,
      'time_grid':tgrid,'resolution':{'N':N,'L':L,'dx':L/N,'planning_memory_gib':estimated_peak_bytes/(2**30),'core_cells':cells,'core_effective_cells_2over3':eff,
                    'B0_cells':bcells,'B0_effective_cells_2over3':beff,'preflight_qualified':q_res,
                    'note':'Gaussian mollifier is not hard-wall core; knot topology not certified'},
      'stationarity_translation_only':relative,'spectrum':peak,
      'numerical_gates':{'max_energy_relative_drift':mxe,'max_divergence_rms':mxdiv,
                          'conservation_pass':conservation_pass},
      'runtime_seconds':time.monotonic()-t0}
    result['scientific_gates']=scientific_verdict(result,cfg.get('mode')=='qualification')
    heartbeat.stop_watchdog()
    heartbeat.emit(phase='completed',fraction=1,step=nsteps,steps=nsteps,
                   state='COMPLETED_EXPLORATORY',force=True,detail='Scientific gate status in run.json')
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
  try:
   result=simulate(cfg,a.backend,a.device,a.precision,a.upstream_root,a.a075_root,a.require_upstream,a.output)
  except Exception as exc:
   out=Path(a.output)
   if out.is_dir():
    hb=out/'HEARTBEAT.json'
    if hb.exists():
     obj=json.loads(hb.read_text(encoding='utf-8'))
     obj.update({'state':'FAILED','phase':'exception','detail':type(exc).__name__+': '+str(exc)})
     hb.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8')
     with (out/'PROGRESS.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(obj)+'\n')
    failed={'schema':'SST-TCM-RUN-1','version':'v0.1.2','configuration':cfg,
     'execution_status':'FAILED','backend':'attempted_'+a.backend,'provenance':{'status':'NOT_VERIFIED'},
     'scientific_gates':{'G2_DIVERGENCE_CONSERVATION':'BLOCKED','G4_INTRINSIC_EIGENMODE':'BLOCKED'},
     'numerical_gates':{},'failure':{'type':type(exc).__name__,'reason':str(exc)}}
    if not (out/'run.json').exists(): (out/'run.json').write_text(json.dumps(failed,indent=2)+'\n')
    report=subprocess.run([sys.executable,str(top_dir()/'scripts'/'report_single_run.py'),'--run',str(out/'run.json')])
    print('A084 FAILURE REPORT:',out/'FALSIFIER_REPORT.pdf',flush=True)
   raise
  proc=subprocess.run([sys.executable,str(top_dir()/'scripts'/'report_single_run.py'),
       '--run',str(Path(a.output)/'run.json')])
  if proc.returncode:raise RuntimeError('AUTO_REPORT_FAILED: existing scientific run preserved; rerun report_single_run.py')
  print(json.dumps({'output':a.output,'report':str(Path(a.output)/'FALSIFIER_REPORT.pdf'),
       'backend':result['backend'],'gates':result['scientific_gates'],'spectrum':result['spectrum']},indent=2))
if __name__=='__main__':main()
