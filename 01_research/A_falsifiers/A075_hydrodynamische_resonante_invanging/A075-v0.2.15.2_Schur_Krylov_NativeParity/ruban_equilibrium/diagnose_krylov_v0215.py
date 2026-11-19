"""A075 v0.2.15.1: evidence-first Jacobian, gauge, and inexact Newton diagnostics.

The physical residual is Ruban T(2,3) GL4 regularized Biot--Savart + local
induction, not 3D Euler.  This file never promotes finite-N roots to continuous
Euler equilibrium.  Right-preconditioned GMRES, independent central differences,
and two translation/rotation phase conditions are tested.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, os, sys, time, zipfile
from pathlib import Path
import numpy as np
from scipy.sparse.linalg import LinearOperator, gmres
from .core import DELTA, GAMMA
from .free_gauge_nk import GaugeSlice, eval_system, InvalidCurve
from .gauss_jvp import evaluate_and_jvp
from .gauss_fast import field_gauss_fast
from .independent_quadrature import field_gauss
from .qualification_v0213 import refit_speeds
from .runner import verify

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT/'inputs'/'parent_v0214'
PREFIX = 'A075_Hydrodynamische_Resonante_Invanging'
VERSION = 'v0.2.15.1'


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def jsonwrite(path,obj):
 p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
 p.write_text(json.dumps(obj,indent=2,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n',encoding='utf8')

def starting_point(n):
 f=PARENT/f'GAUSS_N{n}_CANDIDATE.npz'
 if not f.is_file():raise FileNotFoundError('Required hash-pinned v0.2.14 candidate missing: '+str(f))
 p=json.loads((PARENT/'PARENT_NPZ_SHA256.json').read_text(encoding='utf8'))
 if sha(f)!=p[f.name]:raise ValueError('PARENT_SHA256_MISMATCH')
 with np.load(f,allow_pickle=False) as z:
  ref=np.array(z['source_reference_points'],dtype=float)
  u=np.array(z['normal_displacements'],dtype=float)
  vel=np.array(z['axial_velocity'],dtype=float)
  pos=np.array(z['points'],dtype=float)
 g=GaugeSlice.from_reference(ref)
 y=np.r_[u.ravel(),vel/GAMMA]
 if len(y)!=2*n+2:raise ValueError('Candidate length mismatch')
 dif=float(np.max(np.abs(g.coordinates(y)-pos)))
 if dif>2e-11:raise ValueError('CANDIDATE_GEOMETRY_PARITY_FAILED '+str(dif))
 return g,y,{'sha256':sha(f),'geometry_parity_max_abs':dif,'source_path':str(f.relative_to(ROOT))}


def residual(g,y):
 return eval_system(g,y,velocity_function=lambda x:field_gauss_fast(x,order=4,delta=DELTA))


def analytic(g,y,v):return evaluate_and_jvp(g,y,v,order=4,delta=DELTA)[1]


def checked_jvp(g,y,vec,steps=(3e-5,1.5e-5,7.5e-6)):
 an=analytic(g,y,vec)
 rows=[]
 for h in steps:
  den=max(1.,float(np.linalg.norm(vec)))
  hh=h/den
  fp,_=residual(g,y+hh*vec)
  fm,_=residual(g,y-hh*vec)
  fd=(fp-fm)/(2*hh)
  rel=float(np.linalg.norm(fd-an)/max(np.linalg.norm(fd),np.linalg.norm(an),1e-15))
  rows.append({'step_scale':h,'central_fd_rel_jvp_error':rel,
   'finite_difference_jv_norm':float(np.linalg.norm(fd)),
   'analytic_jv_norm':float(np.linalg.norm(an))})
 return rows


def preconditioner(n,strength=0.008,rotate=True):
 """The v0.2.14 RIGHT preconditioner P; J P z = -F, Delta y = P z."""
 freq=np.fft.fftfreq(n,d=1/n)
 filt=1/(1+strength*freq*freq)
 def P(v):
  a=np.asarray(v[:-2],float).reshape(n,2)
  a=np.fft.ifft(np.fft.fft(a,axis=0)*filt[:,None],axis=0).real
  if rotate:a=np.stack((-a[:,1],a[:,0]),axis=1)
  return np.r_[a.ravel(),v[-2:]]
 return P


def gauge_rank(g):
 q=g.phase_orthobasis
 ss=np.linalg.svd(q,compute_uv=False)
 # Gauge.phase() is Q.T*y/ sqrt(N). Its two nonzero singular values:
 phase_ss=(ss/np.sqrt(g.n)).tolist()
 return {'phase_orthobasis_rank':int(np.linalg.matrix_rank(q)),
         'phase_operator_singular_values':phase_ss,
         'phase_orthonormality_error':float(np.linalg.norm(q.T@q-np.eye(2))),
         'phase_vectors_normal_graph_norms':np.linalg.norm(q,axis=0).tolist(),
         'note':'Two positive phase singular values establish two independent constraints. They do not prove absence of OTHER Jacobian null modes.'}


def projected_singulars(g,y,k=12,seed=20261112):
 """Restricted JQ singular values on a FIXED k-dimensional subspace; never global s_min(J)."""
 rng=np.random.default_rng(seed)
 dim=len(y)
 Q=rng.standard_normal((dim,k))
 # Retain both phase subspaces and velocity columns as targeted directions.
 if k>=4:
  Q[:,0]=np.r_[g.phase_orthobasis[:,0],0.,0.]
  Q[:,1]=np.r_[g.phase_orthobasis[:,1],0.,0.]
  Q[:,2]=0.;Q[-2,2]=1.
  Q[:,3]=0.;Q[-1,3]=1.
 Q,_=np.linalg.qr(Q,mode='reduced')
 Y=np.column_stack([analytic(g,y,Q[:,i]) for i in range(k)])
 s=np.linalg.svd(Y,compute_uv=False)
 return {'subspace_dim':k,'restricted_singular_values_JQ':s.tolist(),
         'restricted_smallest':float(s[-1]),'restricted_largest':float(s[0]),
         'restricted_condition_ratio':float(s[0]/max(s[-1],1e-300)),
         'scope':'SINGULAR VALUES ON ONE FINITE K-DIMENSIONAL DOMAIN SUBSPACE, NOT FULL JACOBIAN MINIMUM'}


def gmres_trial(g,y,f,*,restart=40,cycles=2,rtol=.02, preconditioned=True,strength=.008,max_seconds=65.0):
 n=len(y);P=preconditioner(g.n,strength) if preconditioned else lambda q:q
 logs=[]
 t0=time.perf_counter()
 def mv(z):return analytic(g,y,P(z))
 A=LinearOperator((n,n),matvec=mv,dtype=np.float64)
 class KrylovBudgetStop(RuntimeError):pass
 def record(r):
  logs.append(float(r))
  if time.perf_counter()-t0>max_seconds:
   raise KrylovBudgetStop('KRYLOV_WALLTIME_BUDGET_EXCEEDED')
 try:
  z,info=gmres(A,-f,rtol=rtol,atol=0.,restart=restart,maxiter=cycles,
               callback=record,callback_type='pr_norm')
 except KrylovBudgetStop:
  return {'right_preconditioned':bool(preconditioned),'gmres_info':None,
      'gmres_steps':len(logs),'gmres_callback_residual':logs,
      'unpreconditioned_relative_linear_residual':None,
      'P_weighted_residual_diagnostic':None,'runtime_seconds':time.perf_counter()-t0,
      'correction_norm':None,'stopping_met':False,'budget_exceeded':True,
      'P_weighted_note':'No GMRES iterate returned on interruption; no Newton correction accepted.',
      'direction':None}
 dy=P(z)
 # Audit original physical linear equation, NOT just callback preconditioned residual.
 r=analytic(g,y,dy)+f
 rrel=float(np.linalg.norm(r)/max(np.linalg.norm(f),1e-300))
 weighted=float(np.linalg.norm(P(r))/max(np.linalg.norm(P(f)),1e-300)) if preconditioned else rrel
 return {'right_preconditioned':bool(preconditioned),'gmres_info':int(info),'gmres_steps':len(logs),
         'gmres_callback_residual':logs,'unpreconditioned_relative_linear_residual':rrel,
         'P_weighted_residual_diagnostic':weighted,'runtime_seconds':time.perf_counter()-t0,
         'correction_norm':float(np.linalg.norm(dy)),
         'stopping_met':bool(info==0 and rrel<=rtol*(1+1e-7)),
         'P_weighted_note':'Weighted diagnostic; P is RIGHT preconditioner, not a certified LEFT inverse.',
         'direction':dy}


def run(n,*,max_newton,restart,cycles,rtol,ritz_dim,jvp_samples,allow_expensive,run_id,max_krylov_seconds=65.0):
 if not allow_expensive and n>256:raise ValueError('Use --allow-expensive for N>256')
 if n not in (64,128,256,512,1024,1280,1536,2048):raise ValueError('Allowed even N only')
 if n!=1280 and (PARENT/f'GAUSS_N{n}_CANDIDATE.npz').exists() is False:
  raise FileNotFoundError('Use an existing v0.2.14 source for requested N')
 if not run_id or not all(a.isalnum() or a in '-_' for a in run_id):raise ValueError('Invalid run ID')
 if not(4<=restart<=160 and 1<=cycles<=10 and 0<rtol<1 and 0<=max_newton<=10):raise ValueError('Unsafe solver settings')
 if n>256 and max_newton>5:raise ValueError('High-N budget exceeded; phase execution in fresh runs')
 out=ROOT/f'{PREFIX}_{VERSION}-outputs'/run_id
 if out.exists():raise FileExistsError('IMMUTABLE_RUN_ID_EXISTS')
 out.mkdir(parents=True)
 src=verify()
 from tools.canonical_basis import verify_framework,verify_seed,verify_generator_manifest
 fw=verify_framework(); canonical_seed=verify_seed(); euler_pin=verify_generator_manifest()
 g,y,origin=starting_point(n)
 f,meta=residual(g,y)
 # Verify exact source + field before running diagnostic.
 config={'version':VERSION,'N':n,'delta':DELTA,'lambda_model':'Ruban_2018_unchanged',
         'gamma':GAMMA,'quadrature':'Gauss-Legendre 4-point inside residual and analytic JVP',
         'holdout_quadrature':'Gauss-Legendre 6-point independently implemented',
         'max_newton':max_newton,'restart':restart,'cycles':cycles,'linear_rtol':rtol,
         'initial_source':origin,'source_verification':src,
         'framework_selected':'SST_Falsifier_Framework_v1.1.2-CANONICAL_FROZEN',
         'framework_runtime_executed':False,'framework_canonical_source_verification':fw,
         'ruban_canonical_seed_verification':canonical_seed,'euler_generator_source_pin':euler_pin,
         'app07_contract_version':'1.0.0',
         'backend_python_executed':True,'backend_cpp_executed':False,'backend_gpu_executed':False}
 jsonwrite(out/'RUN_CONFIG.json',config)
 gauge_data=gauge_rank(g)
 jsonwrite(out/'GAUGE_AUDIT.json',gauge_data)
 rng=np.random.default_rng(20261112)
 jv_rows=[]
 for i in range(jvp_samples):
  d=rng.normal(size=len(y));d/=np.linalg.norm(d)
  if i==0:d[:-2]=0.;d[-2]=1.;d[-1]=0.
  if i==1:d[:-2]=0.;d[-2]=0.;d[-1]=1.
  jv_rows.append({'direction_index':i,'results':checked_jvp(g,y,d)})
 jsonwrite(out/'JVP_HOLDOUT.json',jv_rows)
 sv=projected_singulars(g,y,k=ritz_dim)
 jsonwrite(out/'RESTRICTED_SINGULAR_VALUES.json',sv)
 history=[];linear_trials=[]
 initial=meta['epsilon'];initial_f_norm=float(np.linalg.norm(f))
 # unpreconditioned baseline with small fixed budget, never claim it is the main run.
 print(f'[A075][N={n}] baseline GMRES without preconditioner, restart={min(restart,16)} cycles=1',flush=True)
 raw=gmres_trial(g,y,f,restart=min(restart,16),cycles=1,rtol=rtol,preconditioned=False)
 linear_trials.append({'stage':'initial_unpreconditioned_control',**{k:v for k,v in raw.items() if k!='direction'}})
 jsonwrite(out/'CHECKPOINT.json',{'state':'INITIAL_DIAGNOSTICS_FINISHED','N':n,
   'initial_epsilon':initial,'last_accepted_newton_iteration':-1,'spectrum':'BLOCKED'})
 for it in range(max_newton):
  f,meta=residual(g,y)
  print(f'[A075][N={n}] Newton {it}, epsilon={meta["epsilon"]:.9e}',flush=True)
  trial=gmres_trial(g,y,f,restart=restart,cycles=cycles,rtol=rtol,preconditioned=True,max_seconds=max_krylov_seconds)
  dy=trial.pop('direction')
  linear_trials.append({'stage':f'newton_{it}',**trial})
  if trial.get('budget_exceeded'):
   history.append({'iteration':it,'epsilon_before':meta['epsilon'],'stop':'KRYLOV_BUDGET_EXCEEDED',
    'gmres_steps':trial['gmres_steps']})
   jsonwrite(out/'CHECKPOINT.json',{'state':'KRYLOV_BUDGET_EXCEEDED','N':n,
    'last_accepted_newton_iteration':it-1,'last_residual':meta['epsilon'],
    'spectrum':'BLOCKED'})
   break
  row={'iteration':it,'epsilon_before':meta['epsilon'],'gauge_before':meta['gauge_norm'],
       'gmres_info':trial['gmres_info'],'gmres_true_relative_residual':trial['unpreconditioned_relative_linear_residual'],
       'gmres_steps':trial['gmres_steps'],'restart':restart,'cycles':cycles}
  # Standard inexact Newton: reject unreliable linear step but keep diagnostic.
  if not np.isfinite(dy).all() or np.linalg.norm(dy)>1e4:
   row['stop']='BAD_LINEAR_STEP';history.append(row);break
  merit=float(np.linalg.norm(f)/np.sqrt(n));accepted=False
  for j in range(18):
   a=2.**(-j)
   try:
    next_f,next_meta=residual(g,y+a*dy)
   except (InvalidCurve,ValueError,FloatingPointError):continue
   next_merit=float(np.linalg.norm(next_f)/np.sqrt(n))
   if next_merit<merit*(1-1e-5*a):
    y=y+a*dy; row.update({'accepted':True,'line_alpha':a,'epsilon_after':next_meta['epsilon'],
                          'linear_stop_met':trial['stopping_met']});accepted=True;break
  if not accepted:
   row['stop']='LINESEARCH_STALLED'
  history.append(row)
  if accepted:
   np.savez_compressed(out/f'ACCEPTED_NEWTON_IT{it:02d}_STATE.npz',y=y,
     reference=g.reference,points=g.coordinates(y))
  jsonwrite(out/'CHECKPOINT.json',{'state':'NEWTON_STEP_FINISHED','N':n,
    'last_accepted_newton_iteration':it if accepted else it-1,
    'last_accepted_state':f'ACCEPTED_NEWTON_IT{it:02d}_STATE.npz' if accepted else None,
    'last_residual':next_meta['epsilon'] if accepted else meta['epsilon'],
    'spectrum':'BLOCKED'})
  if not accepted:break
  if next_meta['epsilon']<=1e-8 and next_meta['gauge_norm']<=1e-8:break
 f_final,fin=residual(g,y)
 x=g.coordinates(y)
 v4=field_gauss_fast(x,order=4,delta=DELTA)
 v6=field_gauss(x,order=6,delta=DELTA)
 vf=refit_speeds(x,v6)
 from .core import derivative
 sp=np.linalg.norm(derivative(x),axis=1);t=derivative(x)/sp[:,None]
 vdiff=v4-v6;normaldiff=vdiff-np.sum(vdiff*t,axis=1)[:,None]*t
 quad=float(np.sqrt(np.sum(sp*np.sum(normaldiff*normaldiff,axis=1))/np.sum(sp))/GAMMA)
 maxedge=float(np.max(np.linalg.norm(np.roll(x,-1,axis=0)-x,axis=1))/DELTA)
 jvp_worst=max(r['central_fd_rel_jvp_error'] for j in jv_rows for r in j['results'])
 last=next((r for r in reversed(linear_trials) if r['stage'].startswith('newton_')),None)
 gs={'G0_source_sha256':{'status':'PASS','reason':'Hash-pinned A007/A075 + v0.2.14 input verified'},
     'G1_core_spacing':{'status':'PASS' if maxedge<=.25 else 'FAIL','reason':f'max edge / delta = {maxedge:.6g}; required <=0.25'},
     'G2_JVP_independent_difference':{'status':'PASS' if jvp_worst<=2e-3 else 'FAIL','reason':f'worst central FD relative derivative error = {jvp_worst:.6g}'},
     'G3_phase_rank':{'status':'PASS' if gauge_data['phase_orthobasis_rank']==2 else 'FAIL','reason':'Two independent axial phase constraints'},
     'G4_true_Krylov_residual':{'status':'PASS' if last and last['stopping_met'] else 'FAIL' if last and not last.get('budget_exceeded') else 'UNRESOLVED' if last else 'NOT_EXECUTED','reason':'Original-system norm |J dy + F|/|F|, not just GMRES callback'},
     'G5_Gauss_independent_holdout':{'status':'PASS' if quad<=1e-7 else 'FAIL','reason':f'GL4/GL6 normal field mismatch = {quad:.6g}'},
     'G6_exact_base_equilibrium':{'status':'PASS' if fin['epsilon']<=1e-8 and fin['gauge_norm']<=1e-8 and history and last and last['stopping_met'] else 'UNRESOLVED' if last and last.get('budget_exceeded') else 'FAIL','reason':f'epsilon = {fin["epsilon"]:.6g}; solver status and phase must qualify'},
     'G7_three_grid_convergence':{'status':'NOT_EXECUTED','reason':'Pilot N only; no automatic higher N'},
     'G8_complete_spectrum':{'status':'BLOCKED','reason':'Requires 3 separately qualified roots and independently converged continuum spectrum'},
     'G9_second_backend':{'status':'NOT_EXECUTED','reason':'No C++ or Intel/CUDA numerical kernel executed'},
     'G10_framework_v112_certify':{'status':'NOT_EXECUTED','reason':'Separate Framework v1.1.2 CANONICAL_FROZEN runtime not invoked on this Linux execution host'}}
 status='EQUILIBRIUM_UNRESOLVED_SPECTRUM_BLOCKED' if gs['G6_exact_base_equilibrium']['status']!='PASS' else 'FINITE_N_ROOT_REQUIRES_MULTI_GRID'
 summary={'version':VERSION,'N':n,'parent_initial_epsilon':initial,'parent_initial_norm':initial_f_norm,
   'final_epsilon_GL4':fin['epsilon'],'final_epsilon_GL6_refit':vf['epsilon'],
   'U_final':fin['U'],'Omega_final':fin['Omega'],'phase_gauge':fin['gauge_norm'],
   'max_edge_over_delta':maxedge,'quad_GL4_vs_GL6_normal':quad,
   'JVP_central_fd_worst':jvp_worst,'restricted_singulars':sv,
   'newton_iterations_accepted':sum(bool(h.get('accepted')) for h in history),
   'status':status,'gates':gs,'backend_lanes':{'python_cpp_reference':'PYTHON_FP64_EXECUTED','intel_arc_or_nvidia_cuda':'NOT_EXECUTED'},
   'framework_runtime':'CANONICAL_FROZEN_SOURCE_VERIFIED_RUNTIME_NOT_EXECUTED',
   'paper_trajectory_reproduced':False,'continuum_equilibrium_proven':False,
   'nonlinear_stability_proven':False,'physical_euler_stability_proven':False}
 jsonwrite(out/'SCIENTIFIC_ASSESSMENT.json',summary)
 jsonwrite(out/'LINEAR_SOLVER_TRIALS.json',linear_trials)
 jsonwrite(out/'NEWTON_HISTORY.json',history)
 np.savez_compressed(out/f'A075_N{n}_DIAGNOSED_CANDIDATE.npz',points=x,reference=g.reference,
    y=y,initial_sha256=origin['sha256'])
 with (out/'LINEAR_RESIDUAL_SERIES.csv').open('w',newline='',encoding='utf8') as o:
  wr=csv.writer(o);wr.writerow(['trial','krylov_index','relative_linear_residual_callback'])
  for tr in linear_trials:
   for idx,val in enumerate(tr['gmres_callback_residual']):wr.writerow([tr['stage'],idx+1,val])
 with (out/'NEWTON_RESIDUAL_SERIES.csv').open('w',newline='',encoding='utf8') as o:
  wr=csv.writer(o);wr.writerow(['newton_iter','epsilon_before','epsilon_after'])
  for h in history:wr.writerow([h['iteration'],h['epsilon_before'],h.get('epsilon_after','')])
 man={str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file()}
 jsonwrite(out/'MANIFEST_SHA256.json',{'algorithm':'SHA256','files':man})
 print('[A075] FINAL ', json.dumps({'eps':fin['epsilon'],'krylov':last['unpreconditioned_relative_linear_residual'] if last else None,'status':status}),flush=True)
 return out


def main(argv=None):
 p=argparse.ArgumentParser()
 p.add_argument('mode',choices=['PILOT','SELFTEST_INPUT'])
 p.add_argument('--n',type=int,default=1280)
 p.add_argument('--run-id',default='')
 p.add_argument('--max-newton',type=int,default=2)
 p.add_argument('--restart',type=int,default=40)
 p.add_argument('--cycles',type=int,default=2)
 p.add_argument('--rtol',type=float,default=.02)
 p.add_argument('--ritz-dim',type=int,default=12)
 p.add_argument('--jvp-samples',type=int,default=3)
 p.add_argument('--allow-expensive',action='store_true')
 p.add_argument('--max-krylov-seconds',type=float,default=65.0)
 a=p.parse_args(argv)
 if a.mode=='SELFTEST_INPUT':
  verify();g,y,src=starting_point(a.n);print(json.dumps(src,indent=2));return 0
 run(a.n,max_newton=a.max_newton,restart=a.restart,cycles=a.cycles,rtol=a.rtol,
    ritz_dim=a.ritz_dim,jvp_samples=a.jvp_samples,allow_expensive=a.allow_expensive,
    run_id=a.run_id,max_krylov_seconds=a.max_krylov_seconds)
 return 0
if __name__=='__main__':raise SystemExit(main())
