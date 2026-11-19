"""A075-v0.2.15.1 -> genuine app_07 v0.2.0 report contract, with no science promotion."""
from __future__ import annotations
import argparse,csv,hashlib,json,os,sys
from pathlib import Path
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parents[1]

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text(encoding='utf8'))

def create(run_dir):
 d=Path(run_dir).resolve()
 if not(d/'SCIENTIFIC_ASSESSMENT.json').is_file():raise FileNotFoundError('SCIENTIFIC_ASSESSMENT.json required')
 assess=load(d/'SCIENTIFIC_ASSESSMENT.json'); config=load(d/'RUN_CONFIG.json')
 e=[]
 for id,fn in [('run_config','RUN_CONFIG.json'),('assessment','SCIENTIFIC_ASSESSMENT.json'),
   ('solver_trials','LINEAR_SOLVER_TRIALS.json'),('newton','NEWTON_HISTORY.json'),
   ('jvp','JVP_HOLDOUT.json'),('gauge','GAUGE_AUDIT.json'),('ritz','RESTRICTED_SINGULAR_VALUES.json'),
   ('series','LINEAR_RESIDUAL_SERIES.csv'),('parent_hash','MANIFEST_SHA256.json')]:
  p=d/fn
  if p.is_file():e.append({'id':id,'kind':'measured-run-artifact','origin':str(p),
    'sha256':digest(p),'verification':'VERIFIED_LOCAL_SHA256',
    'note':'Content verified against local file; physical inference remains separate.'})
 refs={q['id'] for q in e}
 gates=[]
 for k,v in assess['gates'].items():
  ev=['assessment']
  if 'JVP' in k:ev+=['jvp']
  if 'phase' in k:ev+=['gauge']
  if 'Krylov' in k:ev+=['solver_trials']
  gates.append({'id':k,'question':k.replace('_',' '),'status':v['status'],
     'evidence_refs':[i for i in ev if i in refs],
     'justification':v['reason']})
 lines=list(csv.DictReader((d/'LINEAR_RESIDUAL_SERIES.csv').open(encoding='utf8')))
 groups={}
 for row in lines:groups.setdefault(row['trial'],[]).append(row)
 series=[]
 for trial,values in groups.items():
  if len(values)<2:continue
  series.append({'name':'GMRES true-space callback diagnostic - '+trial,
    'x':[float(v['krylov_index']) for v in values],
    'y':[float(v['relative_linear_residual_callback']) for v in values],
    'x_label':'Krylov iteration','y_label':'Relative GMRES residual',
    'source_evidence':'series','note':'Reported GMRES relative residual; final original-system norm separately recorded in solver_trials.json.'})
 jvp=load(d/'JVP_HOLDOUT.json')
 if jvp:
  vals=jvp[-1]['results']
  series.append({'name':'Jacobian-vector central difference consistency',
    'x':[float(r['step_scale']) for r in vals],
    'y':[float(r['central_fd_rel_jvp_error']) for r in vals],
    'x_label':'Finite difference step scale','y_label':'Relative Jv discrepancy',
    'source_evidence':'jvp','note':'Independent central finite difference on the same GL4 residual.'})
 cv=load(d/'RESTRICTED_SINGULAR_VALUES.json')
 if cv['subspace_dim']>=2:
  series.append({'name':'Restricted JQ singular values (NOT full Jacobian spectrum)',
    'x':list(range(1,cv['subspace_dim']+1)),
    'y':list(cv['restricted_singular_values_JQ']),
    'x_label':'Descending singular value index','y_label':'sigma(J Q)',
    'source_evidence':'ritz','note':'Restricted k-dimensional subspace only; cannot establish actual smallest singular value of J.'})
 completed={'id':'PY_REFERENCE_N1280','backend':'Python NumPy FP64 + Numba',
    'status':'COMPLETED_EXPLORATORY','evidence_refs':['assessment','solver_trials'],
    'metrics':{'N':int(assess['N']),'initial_eps':float(assess['parent_initial_epsilon']),
               'final_eps':float(assess['final_epsilon_GL4']),
               'jvp_worst':float(assess['JVP_central_fd_worst'])},
    'note':'Actual Python matrix-free Jacobian diagnosis; no physical or production certification.'}
 runs=[completed,
  {'id':'CPP_INDEPENDENT','backend':'C++17 reference','status':'NOT_EXECUTED','evidence_refs':[],
   'note':'Not built or run; C++ tests in template do not count as A075 science.'},
  {'id':'GPU_INDEPENDENT','backend':'Intel Arc SYCL or NVIDIA CUDA','status':'NOT_EXECUTED','evidence_refs':[],
   'note':'No A075 GPU field/Jacobian kernel executed; driver probe is not science.'},
  {'id':'FRAMEWORK_V112_CANONICAL','backend':'Framework v1.1.2 CANONICAL_FROZEN','status':'NOT_EXECUTED','evidence_refs':[],
   'note':'Release metadata inspected; FREEZE/BASIC/FULL/CERTIFY not executed.'}]
 obj={'contract_version':'1.0.0','report_id':'A075_v0215_'+d.name,
 'family':{'catalog_id':'A075','version':'v0.2.15.1','title':'Ruban T23 Jacobian and Krylov diagnostic',
           'plugin':'generic','source_path':str(ROOT)},
 'framework':{'name':'SST Falsifier Framework','version':'1.1.2 CANONICAL_FROZEN',
              'verification_status':'SOURCE_PINNED_CANONICAL_FROZEN_RUNTIME_NOT_EXECUTED',
              'reporter_role':'RENDER_ONLY_NO_SCIENCE_PROMOTION'},
 'research':{'question':'Why does the gauge-fixed Ruban T(2,3) Newton correction J dy = -F converge slowly at N=1280 despite accurate independent Gauss quadratures?',
  'hypothesis':'The slow solve is associated with poor Jacobian conditioning and/or incomplete symmetry constraints, not a proven physical instability.',
  'falsification_criterion':'If original-system GMRES residual remains above the preregistered threshold, keep equilibrium and spectrum unresolved.',
  'scope':'Finite-N regularized Biot-Savart plus local induction. No continuum or physical Euler claim.'},
 'methods':[
  {'name':'Gauge-fixed moving-relative-equilibrium residual',
   'description':'Two normal directions per vertex and two axial phase conditions. Translation U and rotation Omega are unknowns. R0=1, Gamma=2pi, delta=0.05.',
   'equations':[{'latex':r'F(y)=P_{\perp}(V_{\delta}[X]-U e_z-\Omega e_z\times X)',
                 'status':'DEFINED','caption':'Normal residual; both velocities are fitted unknowns.'}]},
  {'name':'Newton-Krylov and original-system stopping',
   'description':'Analytical GL4 Jacobian-vector product, independently checked by central finite differences; right-preconditioned GMRES. Jv uses the exact same operator as F.',
   'equations':[{'latex':r'J(y)\Delta y=-F(y),\quad r_{\rm lin}=\|J\Delta y+F\|_2/\|F\|_2',
                  'status':'STANDARD','caption':'True linear residual, distinct from physical epsilon.'}]},
  {'name':'Restricted singular-value conditioning',
   'description':'The k singular values of JQ are only subspace diagnostics. Neither the minimum singular value of full J nor a continuum spectrum is claimed.',
   'equations':[{'latex':r'\sigma_{\min}(JQ)\geq\sigma_{\min}(J)\quad (Q^T Q=I)',
                  'status':'STANDARD','caption':'Smallest restricted singular value is an upper bound on the global smallest value.'}]}
 ],
 'evidence':e,'runs':runs,'gates':gates,
 'conclusion':{'scientific_status':'UNRESOLVED',
  'observed':f"N={assess['N']}; GL4 epsilon changed {assess['parent_initial_epsilon']:.6g} -> {assess['final_epsilon_GL4']:.6g}. No certified root.",
  'unresolved':'Jacobian true linear convergence, full-space near-null vectors, 3 independent grid roots, full gauge-fixed stability spectrum.',
  'next_experiment':'Repair/benchmark right preconditioner and gauge-neutral directions; rerun N1280 with genuine linear residual closure before N1536/N2048.',
  'limitations':['Only one full research backend','No Framework v1.1.2 frozen runtime','Full Jacobian singular spectrum not computed','Continuum Euler untested']},
 'references':[{'key':'Ruban2018','citation':'V. P. Ruban (2018), Long-lived quantum vortex knots, JETP Letters 107, 307-311, DOI:10.1134/S0021364018050120.'},
               {'key':'SaadSchultz1986','citation':'Y. Saad and M. H. Schultz (1986), GMRES: A generalized minimal residual algorithm for solving nonsymmetric linear systems, SIAM Journal on Scientific and Statistical Computing 7(3), 856-869, DOI:10.1137/0907058.'}],
 'series':series,'report_options':{'include_contract_appendix':True,'language':'nl',
                                  'title':'A075-v0.2.15.1 Ruban Newton-Krylov Jacobian conditioning - Falsifier Report'},
 'raw_source':{'parent_version':'A075-v0.2.14','parent_sha256':config['initial_source']['sha256'],
   'simulation_scope':'REGULARIZED_FILAMENT_NOT_3D_EULER','framework_runtime_status':'NOT_EXECUTED',
   'scientific_status':assess['status']}}
 validator=Draft202012Validator(load(ROOT/'reporting/report_contract_v1.schema.json'))
 er=list(validator.iter_errors(obj))
 if er:raise ValueError('APP07_SCHEMA_INVALID: '+str(er[0]))
 path=d/'report_contract.json'
 if path.exists():raise FileExistsError('CREATE_ONLY_REPORT_CONTRACT '+str(path))
 path.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
 return path

def main():
 p=argparse.ArgumentParser();p.add_argument('--run-dir',required=True);a=p.parse_args()
 print(create(a.run_dir))
if __name__=='__main__':main()
