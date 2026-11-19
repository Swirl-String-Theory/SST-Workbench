"""A075 v0.2.15.2: immutable N1280 Fourier-symbol preconditioner pilot.

Finite-N regularized filament only; 2 hardware lanes are independent of this
solver run and receive their own status receipts. Never marks GPU as PASS.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,os,sys,time
from pathlib import Path
import numpy as np
from .native_parity_v02152 import sh
from ruban_equilibrium.diagnose_krylov_v0215 import starting_point,residual,checked_jvp,gauge_rank
from ruban_equilibrium.deflated_krylov_v02152 import solve_trial
from ruban_equilibrium.gauss_fast import field_gauss_fast
from ruban_equilibrium.independent_quadrature import field_gauss
from ruban_equilibrium.qualification_v0213 import refit_speeds
from ruban_equilibrium.core import GAMMA,DELTA,derivative
from tools.canonical_basis import verify_framework,verify_seed,verify_generator_manifest
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'inputs'/'local_v02151'/'A075_N1280_DIAGNOSED_CANDIDATE.npz'
PINS=ROOT/'inputs'/'local_v02151'/'SOURCE_PIN.json'

def write(p,obj):Path(p).write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf8')
def run(run_id,cycles=4,restart=80,rtol=.02,scan_count=8):
 if not(run_id and all(c.isalnum() or c in '-_' for c in run_id)):raise ValueError('bad run id')
 if not(2<=cycles<=10 and 20<=restart<=160 and .0001<=rtol<=.05):raise ValueError('bad controls')
 out=ROOT/'A075_Hydrodynamische_Resonante_Invanging_v0.2.15.2-outputs'/run_id
 if out.exists():raise FileExistsError('IMMUTABLE_RUN_ID_EXISTS')
 out.mkdir(parents=True)
 pins=json.loads(PINS.read_text());assert sh(SOURCE)==pins['source_sha256'], 'SOURCE_HASH_MISMATCH'
 vfw=verify_framework();vseed=verify_seed();veuler=verify_generator_manifest()
 g,_,orig=starting_point(1280)
 with np.load(SOURCE,allow_pickle=False) as z:
  y=np.array(z['y'],copy=True);xprev=np.array(z['points'],copy=True)
 assert np.max(np.abs(g.coordinates(y)-xprev))<2e-12,'SOURCE_GEOMETRY_MISMATCH'
 f,m=residual(g,y)
 initial_eps=m['epsilon']
 print('A075-v0.2.15.2 N=1280 initial epsilon=',initial_eps,flush=True)
 trial=solve_trial(g,y,pre='symbol',restart=restart,cycles=cycles,rtol=rtol,raw_f=f)
 dy=trial.pop('dy')
 assert np.isfinite(dy).all()
 t0=time.time()
 step=0.;accepted=False
 for i in range(17):
  a=2.0**(-i)
  try:
   ft,mt=residual(g,y+a*dy)
   if mt['epsilon']<initial_eps*(1-1e-5*a):
    step=a;accepted=True;break
  except Exception:pass
 if accepted:y1=y+step*dy
 else:y1=y.copy()
 ff,fin=residual(g,y1)
 x=g.coordinates(y1)
 v4=field_gauss_fast(x,order=4,delta=DELTA)
 v6=field_gauss(x,order=6,delta=DELTA)
 sp=np.linalg.norm(derivative(x),axis=1);t=derivative(x)/sp[:,None]
 deltaV=v4-v6;normal=deltaV-np.sum(deltaV*t,axis=1)[:,None]*t
 qdiff=float(np.sqrt(np.sum(sp*np.sum(normal**2,axis=1))/np.sum(sp))/GAMMA)
 gl6eps=float(refit_speeds(x,v6)['epsilon'])
 jv_hold=checked_jvp(g,y1,np.random.default_rng(20261112).normal(size=y1.size))
 gauge=gauge_rank(g)
 max_jvp=max(q['central_fd_rel_jvp_error'] for q in jv_hold)
 source_report={'framework':'1.1.2 CANONICAL_FROZEN','framework_source':vfw,
  'generator':'EulerTrajectoryResolutionGenerator-v0.4.0','generator_manifest':veuler,
  'ruban_seed':vseed,'parent_local_v02151':pins,'parent_a075_v0214':orig}
 write(out/'SOURCE_PROVENANCE.json',source_report)
 write(out/'RUN_CONFIG.json',{'version':'v0.2.15.2','N':1280,'delta':DELTA,'gamma':GAMMA,'B0':77/500,
  'quadrature':'GL4 primary GL6 holdout','preconditioner':'randomized-complex-2x2 Fourier principal symbol 8 probes k<=128',
  'seed':17421,'restart':restart,'cycles':cycles,'target_linear_rtol':rtol,
  'parent_run_id':pins['run_id'],'full_framework_freeze_full_certify_executed':False,
  'model':'REGULARIZED_RUBAN_FILAMENT_NOT_3D_EULER'})
 trace=trial.pop('trace')
 trials={'full_fourier_symbol_GMRES':trial,'true_original_linear_relative_residual':trial['linear_true_relative_residual']}
 write(out/'LINEAR_SOLVER_TRIALS.json',trials)
 with (out/'LINEAR_GMRES_TRACE.csv').open('w',newline='') as h:
  w=csv.writer(h);w.writerow(['krylov_iteration','relative_callback_residual'])
  w.writerows((i+1,xx) for i,xx in enumerate(trace))
 with (out/'NEWTON_RESIDUAL_SERIES.csv').open('w',newline='') as h:
  w=csv.writer(h);w.writerow(['step_fraction','epsilon']);
  for a in [0,.25,.5,.75,1.0]:
   try:v=residual(g,y+a*dy)[1]['epsilon']
   except Exception:v=float('nan')
   if np.isfinite(v):w.writerow([a,v])
 write(out/'JVP_HOLDOUT.json',jv_hold);write(out/'GAUGE_AUDIT.json',gauge)
 np.savez_compressed(out/'A075_N1280_SYMBOL_PRECONDITIONED_CANDIDATE.npz',y=y1,points=x,reference=g.reference,
     previous_state_sha256=pins['source_sha256'],U=fin['U'],Omega=fin['Omega'])
 linear_pass=trial['linear_stop_met'] and trial['linear_true_relative_residual']<=rtol
 root_pass=bool(linear_pass and accepted and fin['epsilon']<=1e-8 and fin['gauge_norm']<=1e-8 and qdiff<=1e-7 and fin['geometry']['max_segment_over_delta']<=.25)
 gs={
  'G0_source_and_runtime_pin':{'status':'PASS','reason':'Canonical source, original A007, local inherited state SHA verified; Framework full runtime not executed'},
  'G1_analytic_JVP_FD':{'status':'PASS' if max_jvp<=2e-3 else 'FAIL','reason':f'FD worst {max_jvp:.6g}'},
  'G2_phase_rank':{'status':'PASS' if gauge['phase_orthobasis_rank']==2 else 'FAIL','reason':'Two phase constraints independent'},
  'G3_Krylov_true_linear':{'status':'PASS' if linear_pass else 'FAIL','reason':f"GMRES info={trial['gmres_info']}; original norm={trial['linear_true_relative_residual']:.9g}; limit={rtol}"},
  'G4_gauss_GL6':{'status':'PASS' if qdiff<=1e-7 else 'FAIL','reason':f'Independent quadrature relative velocity error {qdiff:.6g}'},
  'G5_core_spacing':{'status':'PASS' if fin['geometry']['max_segment_over_delta']<=.25 else 'FAIL','reason':f"max edge/delta={fin['geometry']['max_segment_over_delta']:.6g}"},
  'G6_finite_N_equilibrium':{'status':'PASS' if root_pass else 'FAIL','reason':f"Finite N root eps={fin['epsilon']:.9g} phase={fin['gauge_norm']:.9g}; not continuum Euler"},
  'G7_three_independent_N':{'status':'NOT_EXECUTED','reason':'N=1536,2048 separately optimized roots not yet executed'},
  'G8_spectrum':{'status':'BLOCKED','reason':'No independent three-grid qualification; no spectrum claimed'},
  'G9_CPP_FP64':{'status':'NOT_EXECUTED','reason':'Native C++ parity results stored in separate run receipt; this solo run has no imported native PASS'},
  'G10_GPU_INTEL_DD32_OR_CUDA_FP64':{'status':'NOT_EXECUTED','reason':'Native GPU on target hardware needed; no GPU available on build host'},
  'G11_framework_FULL_CERTIFY':{'status':'NOT_EXECUTED','reason':'Frozen Framework science integration not run; this output is a diagnostic companion'}}
 status='FINITE_N_N1280_QUALIFIED_CONTINUUM_UNRESOLVED' if root_pass else 'EQUILIBRIUM_UNRESOLVED'
 summary={'version':'v0.2.15.2','status':status,'model':'RUBAN_REGULARIZED_FILAMENT',
  'N':1280,'epsilon_before':initial_eps,'epsilon_after':fin['epsilon'],
  'gl6_refit_epsilon':gl6eps,'quadrature_normal_mismatch':qdiff,
  'phase_norm':fin['gauge_norm'],'max_edge_over_delta':fin['geometry']['max_segment_over_delta'],
  'U':fin['U'],'Omega':fin['Omega'],'JVP_holdout_worst':max_jvp,
  'gmres_info':trial['gmres_info'],'gmres_steps':trial['steps'],
  'gmres_true_original_linear_residual':trial['linear_true_relative_residual'],
  'line_search_alpha':step,'line_search_accepted':accepted,'gates':gs,
  'scientific_status':'UNRESOLVED','spectrum_status':'BLOCKED',
  'native_executed_in_this_run':False,'framework_certify':False,
  'continuum_euler_proven':False}
 write(out/'SCIENTIFIC_ASSESSMENT.json',summary)
 man={p.relative_to(out).as_posix():sh(p) for p in out.rglob('*') if p.is_file() and p.name!='MANIFEST_SHA256.json'}
 write(out/'MANIFEST_SHA256.json',{'algorithm':'SHA-256','files':dict(sorted(man.items()))})
 print(json.dumps({k:summary[k] for k in ['status','epsilon_before','epsilon_after','gmres_steps','gmres_true_original_linear_residual','quadrature_normal_mismatch']}),flush=True)
 return out

def main():
 p=argparse.ArgumentParser();p.add_argument('--run-id',required=True);p.add_argument('--restart',type=int,default=80)
 p.add_argument('--cycles',type=int,default=4);p.add_argument('--rtol',type=float,default=.02);a=p.parse_args()
 run(a.run_id,restart=a.restart,cycles=a.cycles,rtol=a.rtol)
 return 0
if __name__=='__main__':raise SystemExit(main())
