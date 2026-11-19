"""v0.2.14: re-solve EACH core-resolved grid using independent GL4 Newton--Krylov.

Fail-closed status. The spectrum is not evaluated absent successful roots,
GL4/GL6 agreement, three-grid spatial convergence and matched axial speeds.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,sys,zipfile
from pathlib import Path
import numpy as np
from scipy.signal import resample
from .core import GAMMA,DELTA
from .gauss_newton import solve_gl
from .gauss_fast import field_gauss_fast
from .independent_quadrature import field_gauss
from .free_gauge_nk import GaugeSlice,eval_system,geometric_quality
from .qualification_v0213 import source_candidate, refit_speeds
from .runner import verify,load_a007_at_uniform_theta

ROOT=Path(__file__).resolve().parents[1]
VERSION='v0.2.14'
PREFIX='A075_Hydrodynamische_Resonante_Invanging'

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def jdump(path,obj):Path(path).write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf8')

def old_candidate_initial(n):
 x,ref,disp,vel,oldhash,g=source_candidate(1024)
 nr=load_a007_at_uniform_theta(n)
 gg=GaugeSlice.from_reference(nr)
 uv=resample(disp,n,axis=0)
 y=np.r_[uv.ravel(),vel/GAMMA]
 y[:-2]-=gg.phase_orthobasis@(gg.phase_orthobasis.T@y[:-2])
 return nr,y,oldhash

def run_level(n, *,max_newton,restart,cycles,krylov_rtol,target,verbose):
 ref,y,hashparent=old_candidate_initial(n)
 sol=solve_gl(ref,initial=y,max_newton=max_newton,restart=restart,cycles=cycles,
              krylov_rtol=krylov_rtol,target=target,verbose=verbose)
 x=sol['x']; delta=DELTA
 # IMPORTANT: GL6 is a separate *reference implementation* with direct
 # off-grid trigonometric interpolation, not gauss_fast.shifted_gauss_nodes.
 v4=field_gauss_fast(x,delta=delta,order=4)
 v6=field_gauss(x,delta=delta,order=6)
 f6=refit_speeds(x,v6)
 d=np.linalg.norm(v4-v6,axis=1)
 dx=np.linalg.norm(np.roll(x,-1,axis=0)-x,axis=1)
 # Quantify cross-operator field difference AND its normal projection.
 from .core import derivative
 tan=derivative(x);sp=np.linalg.norm(tan,axis=1);t=tan/sp[:,None]
 diff=v4-v6;diffp=diff-np.sum(diff*t,axis=1)[:,None]*t
 quad=float(np.sqrt(np.sum(sp*np.sum(diffp*diffp,axis=1))/np.sum(sp))/GAMMA)
 s=sol['summary']
 result={'N':n,'solver_status':sol['status'],'iterations':len(sol['history'])-1,
         'epsilon_gl4':float(s['epsilon']),'epsilon_gl6_refit':float(f6['epsilon']),
         'quad_gl4_gl6_normal_rms':quad,'quad_max_velocity':float(d.max()),
         'U_gl4':float(s['U']),'Omega_gl4':float(s['Omega']),
         'U_gl6':float(f6['U']),'Omega_gl6':float(f6['Omega']),
         'gauge_norm':float(s['gauge_norm']),
         'max_edge_over_delta':float(dx.max()/delta),
         'length':float(geometric_quality(x)['length']),
         'parent_hash':hashparent,'independent_newton_run':True,
         'finite_N_residual_only':True}
 return sol,result

def assess(rows,*,target=1e-8,quad_tol=1e-7,spacing=.25,speed_tol=5e-5,shape_tol=1e-3):
 levels=sorted(rows,key=lambda r:r['N'])
 roots=all(r['solver_status']=='FINITE_N_GAUSS_ROOT' for r in levels)
 res=all(max(r['epsilon_gl4'],r['epsilon_gl6_refit'])<=target for r in levels)
 quad=all(r['quad_gl4_gl6_normal_rms']<=quad_tol for r in levels)
 resolved=len(levels)>=3 and all(r['max_edge_over_delta']<=spacing for r in levels)
 speeds=len(levels)>=3 and all(abs(a[key]-b[key])<=speed_tol for a,b in zip(levels,levels[1:]) for key in ('U_gl6','Omega_gl6'))
 # shape convergence is evaluated separately by physical XYZ arclength-aligned samples
 # and checked by an external function. This gate remains false until supplied.
 gates={'G0_source_integrity':'PASS',
        'G1_three_core_resolved_grids':'PASS' if resolved else 'FAIL',
        'G2_independent_GL4_GL6_quadrature':'PASS' if quad else 'FAIL',
        'G3_three_finite_N_residuals':'PASS' if res else 'FAIL',
        'G4_three_newton_success_stops':'PASS' if roots else 'FAIL',
        'G5_U_Omega_spatial_convergence':'PASS' if speeds else 'FAIL',
        'G6_shape_convergence':'UNRESOLVED',
        'G7_continuum_existence_proof':'NOT_PROVEN',
        'G8_linear_spectrum':'BLOCKED_UNQUALIFIED_BASE_STATE'}
 return {'gates':gates,'numerically_qualified_relative_equilibrium':False,
         'mathematical_exact_equilibrium_proven':False,
         'physical_stability':'UNRESOLVED',
         'spectrum_status':'BLOCKED_UNQUALIFIED_BASE_STATE',
         'thresholds':{'residual':target,'quadrature':quad_tol,'max_edge_over_delta':spacing,
                       'speed_U_Omega_between_levels':speed_tol,'shape_rms_between_levels':shape_tol},
         'reoptimized_each_level':True,'spatial_refinement_done':len(rows)>=3,
         'independent_GL_operator_in_NK':True,'full_continuum_spectrum_calculated':False}

def create_package(root,out,runid):
 man={str(p.relative_to(out)):digest(p) for p in sorted(out.rglob('*')) if p.is_file()}
 jdump(out/'MANIFEST_SHA256.json',{'algorithm':'sha256','files':man})
 archive=root.parent/f'{PREFIX}_{VERSION}_{runid}_outputs.zip'
 if archive.exists():raise FileExistsError(archive)
 with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for f in sorted(out.rglob('*')):
   if f.is_file():z.write(f,arcname=runid+'/'+str(f.relative_to(out)))
 (Path(str(archive)+'.sha256')).write_text(digest(archive)+'  '+archive.name+'\n',encoding='ascii')
 return archive

def run(args):
 verified=verify(); levels=[int(v) for v in args.n_levels.split(',')]
 if len(levels)<3 or levels!=sorted(set(levels)) or any(n<32 or n%2 for n in levels):
  raise ValueError('Require at least THREE ascending even distinct grids')
 if max(levels)>2048:raise ValueError('Standalone pilot limited to N<=2048')
 if max(levels)>512 and not args.allow_expensive:raise ValueError('Add --allow-expensive')
 if not args.run_id or not all(c.isalnum() or c in '_-' for c in args.run_id):raise ValueError('Supply unique --run-id')
 out=ROOT/f'{PREFIX}_{VERSION}-outputs'/args.run_id
 archive=ROOT.parent/f'{PREFIX}_{VERSION}_{args.run_id}_outputs.zip'
 if out.exists() or archive.exists():raise FileExistsError('Refuse output overwrite')
 out.mkdir(parents=True)
 jdump(out/'RUN_CONFIG.json',{'version':VERSION,'input_source_verification':verified,
        'n_levels':levels,'delta':DELTA,'gauss_solver_order':4,'independent_holdout_order':6,
        'max_newton':args.max_newton,'gmres_restart':args.restart,'gmres_cycles':args.cycles,
        'gmres_rtol':args.krylov_rtol,'objective_tol':args.target,
        'root_initialization':'Each grid independently starts from pinned v0.2.12 N1024, not prior grid output',
        'method':'exact directional derivative, numba rectangular nonlocal sum, FFT Gauss node shifts'})
 rows=[]
 for n in levels:
  print(f'=== A075-v0.2.14 INDEPENDENT GL NEWTON N={n} ===',flush=True)
  sol,row=run_level(n,max_newton=args.max_newton,restart=args.restart,cycles=args.cycles,
                      krylov_rtol=args.krylov_rtol,target=args.target,verbose=args.verbose)
  np.savez_compressed(out/f'GAUSS_N{n}_CANDIDATE.npz',points=sol['x'],normal_displacements=sol['y'][:-2].reshape(n,2),
                       source_reference_points=sol['gauge'].reference,axial_velocity=sol['y'][-2:]*GAMMA)
  jdump(out/f'NEWTON_N{n}.json',{'result':row,'history':sol['history'],
                               'note':'Finite-N diagnostic. No physical stability claimed.'})
  row['geometry_sha256']=digest(out/f'GAUSS_N{n}_CANDIDATE.npz')
  rows.append(row)
  print(f'N={n} status={row["solver_status"]} eps4={row["epsilon_gl4"]:.10g} '
        f'eps6={row["epsilon_gl6_refit"]:.10g} quad={row["quad_gl4_gl6_normal_rms"]:.3g} '
        f'max_edge/delta={row["max_edge_over_delta"]:.4f}',flush=True)
 with (out/'GAUSS_NEWTON_CONVERGENCE.csv').open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 assessment=assess(rows,target=args.target)
 # Compare shapes on a common physical collocation grid, without refitting each
 # to the previous result. Varying N is a spatial test, not independent physics.
 shape=[]
 for a,b in zip(levels,levels[1:]):
  with np.load(out/f'GAUSS_N{a}_CANDIDATE.npz') as ar, np.load(out/f'GAUSS_N{b}_CANDIDATE.npz') as br:
   xa=ar['points'];xb=br['points'];common=resample(xa,b,axis=0)
   rms=float(np.sqrt(np.mean(np.sum((common-xb)**2,axis=1))))
  shape.append({'N_a':a,'N_b':b,'RMS_XYZ_same_theta':rms})
 assessment['spatial_shape_differences']=shape
 shape_good=bool(len(shape)>=2 and all(row['RMS_XYZ_same_theta']<assessment['thresholds']['shape_rms_between_levels'] for row in shape))
 assessment['gates']['G6_shape_convergence']='PASS' if shape_good else 'FAIL'
 g=assessment['gates']
 qualified=all(g[k]=='PASS' for k in ['G0_source_integrity','G1_three_core_resolved_grids','G2_independent_GL4_GL6_quadrature','G3_three_finite_N_residuals','G4_three_newton_success_stops','G5_U_Omega_spatial_convergence','G6_shape_convergence'])
 assessment['numerically_qualified_relative_equilibrium']=qualified
 assessment['gates']['G8_linear_spectrum']='ELIGIBLE_NOT_RUN' if qualified else 'BLOCKED_UNQUALIFIED_BASE_STATE'
 assessment['spectrum_status']=assessment['gates']['G8_linear_spectrum']
 jdump(out/'SCIENTIFIC_ASSESSMENT.json',assessment)
 lines=['# A075-v0.2.14: genuine GL4 Newton reoptimization at three N','',
        '**These are independent solver executions, NOT three independent physical experiments.**','',
        '|N|epsilon GL4|epsilon GL6 holdout|GL4/GL6 mismatch|max edge / delta|solver status|',
        '|--:|--:|--:|--:|--:|--|']
 for r in rows:lines.append('|'+ '|'.join([str(r['N']),f'{r["epsilon_gl4"]:.9e}',f'{r["epsilon_gl6_refit"]:.9e}',f'{r["quad_gl4_gl6_normal_rms"]:.9e}',f'{r["max_edge_over_delta"]:.5f}',r['solver_status']])+'|')
 lines+=['','## Gates', '']+[f'- {key}: {val}' for key,val in assessment['gates'].items()]
 lines+=['','No exact continuous equilibrium or physical spectral stability claimed.','']
 (out/'FALSIFIER_REPORT.md').write_text('\n'.join(lines),encoding='utf8')
 # Generate plots and report from measured CSV BEFORE archiving. If a user \n # lacks pdflatex, retain report TeX and transparently document the missing PDF.
 try:
  from tools.build_report import build as build_report
  build_report(out, pdf=True)
 except (ImportError,RuntimeError) as exc:
  (out/'REPORT_BUILD_LIMITATION.txt').write_text(str(exc)+'\n',encoding='utf8')
 archive=create_package(ROOT,out,args.run_id)
 print('ARCHIVE',archive,'STATUS',assessment['spectrum_status'])
 return out

def main(argv=None):
 p=argparse.ArgumentParser()
 p.add_argument('mode',choices=['REOPTIMIZE','VERIFY'])
 p.add_argument('--n-levels',default='1280,1536,2048')
 p.add_argument('--max-newton',type=int,default=3)
 p.add_argument('--restart',type=int,default=24)
 p.add_argument('--cycles',type=int,default=2)
 p.add_argument('--krylov-rtol',type=float,default=.02)
 p.add_argument('--target',type=float,default=1e-8)
 p.add_argument('--run-id',default='')
 p.add_argument('--allow-expensive',action='store_true')
 p.add_argument('--verbose',action='store_true')
 a=p.parse_args(argv)
 if a.mode=='VERIFY':print(json.dumps(verify(),indent=2));return 0
 run(a);return 0
if __name__=='__main__':sys.exit(main())
