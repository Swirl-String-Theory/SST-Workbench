"""Create exact app_07 v0.2.0 contract, then call its verified local API.

The report is a visualization; it does not certify scientific stages.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,os,sys
from pathlib import Path
from .native_parity_v02152 import sh
ROOT=Path(__file__).resolve().parents[1]

def load(p):return json.loads(Path(p).read_text(encoding='utf8'))

def create(root):
 d=Path(root).resolve();assessment=load(d/'SCIENTIFIC_ASSESSMENT.json')
 required=['SOURCE_PROVENANCE.json','RUN_CONFIG.json','SCIENTIFIC_ASSESSMENT.json',
           'LINEAR_SOLVER_TRIALS.json','GAUGE_AUDIT.json','JVP_HOLDOUT.json',
           'LINEAR_GMRES_TRACE.csv','NEWTON_RESIDUAL_SERIES.csv',
           'NATIVE_BACKEND_MATRIX.json']
 evidence=[{'id':p.replace('.','_'),'kind':'actual measurement/receipt','origin':p,
            'sha256':sh(d/p),'verification':'VERIFIED_LOCAL_SHA256',
            'note':'Local-byte-verified does not imply physical model certification'} for p in required]
 ids={k['origin']:k['id'] for k in evidence}
 gates=[]
 for name,value in assessment['gates'].items():
  evid=['SCIENTIFIC_ASSESSMENT.json']
  if 'JVP' in name:evid+=['JVP_HOLDOUT.json']
  if 'GMRES' in name or 'Krylov' in name:evid+=['LINEAR_SOLVER_TRIALS.json']
  if 'CPP' in name or 'GPU' in name:evid+=['NATIVE_BACKEND_MATRIX.json']
  gates.append({'id':name,'question':name.replace('_',' '),'status':value['status'],
                'evidence_refs':[ids[q] for q in evid], 'justification':value['reason']})
 runs=[{'id':'PYTHON_FP64_N1280_NK','backend':'Python/Numba CPU FP64','status':'COMPLETED_EXPLORATORY',
        'evidence_refs':[ids['SCIENTIFIC_ASSESSMENT.json']],
        'metrics':{'eps_final':assessment['epsilon_after'],'gmres_true':assessment['gmres_true_original_linear_residual']},
        'note':'Actually executed: one successful finite-N Newton correction with original-system GMRES stopping'},
       {'id':'CPP_FP64_GL4','backend':'C++17 FP64','status':'PASS' if assessment['gates']['G9_CPP_FP64']['status']=='PASS' else 'NOT_EXECUTED',
        'evidence_refs':[ids['NATIVE_BACKEND_MATRIX.json']],
        'note':'Real compiled native GL4 pair sum. Not whole Newton or Euler backend.'},
       {'id':'NVIDIA_CUDA_FP64_GL4','backend':'NVIDIA CUDA native FP64','status':assessment['backend_lanes']['lane_2']['nvidia_cuda_fp64_gl4_kernel'],
        'evidence_refs':[ids['NATIVE_BACKEND_MATRIX.json']], 'note':'Requires local NVIDIA nvcc and device; no CPU fallback'},
       {'id':'INTEL_ARC_DD32_GL4','backend':'Intel Arc SYCL DD32','status':assessment['backend_lanes']['lane_2']['intel_arc_dd32_gl4_kernel'],
        'evidence_refs':[ids['NATIVE_BACKEND_MATRIX.json']], 'note':'Requires oneAPI icpx and actual Intel GPU, not tested on this host'},
       {'id':'FRAMEWORK_FULL_CERTIFY','backend':'Framework 1.1.2 Canonical Frozen','status':'NOT_EXECUTED',
        'evidence_refs':[ids['SOURCE_PROVENANCE.json']],
        'note':'Framework software source verified; scientific FULL/CERTIFY was not executed'}]
 trace=list(csv.DictReader((d/'LINEAR_GMRES_TRACE.csv').open()))
 nr=list(csv.DictReader((d/'NEWTON_RESIDUAL_SERIES.csv').open()))
 # Adjacent status and historical baseline are deliberately separately labeled.
 series=[{'name':'Measured GMRES residual: Fourier-symbol right preconditioner',
  'x':[float(r['krylov_iteration']) for r in trace],
  'y':[float(r['relative_callback_residual']) for r in trace],
  'x_label':'Krylov iteration','y_label':'relative GMRES residual',
  'source_evidence':ids['LINEAR_GMRES_TRACE.csv'],
  'note':'Recomputed ORIGINAL-system norm at termination = %.9g; threshold 0.02.'%assessment['gmres_true_original_linear_residual']},
 {'name':'Nonlinear Ruban finite-N equilibrium residual along accepted step',
  'x':[float(r['step_fraction']) for r in nr],
  'y':[float(r['epsilon']) for r in nr],
  'x_label':'accepted Newton step fraction','y_label':'dimensionless epsilon',
  'source_evidence':ids['NEWTON_RESIDUAL_SERIES.csv'],
  'note':'Finite-N regularized filament; not exact Euler or continuum equilibrium.'},
 {'name':'Fourier coarse symbol: retained singular-value bands (diagnostic)',
  'x':[float(i) for i in range(1,25)],
  'y':[float(p[0]) for p in load(d/'LINEAR_SOLVER_TRIALS.json')['full_fourier_symbol_GMRES']['meta']['singular_value_pairs'][1:25]],
  'x_label':'Fourier mode','y_label':'largest singular value of estimated 2x2 symbol',
  'source_evidence':ids['LINEAR_SOLVER_TRIALS.json'],
  'note':'Stochastic local symbol, not singular values of full gauge-fixed Jacobian.'}]
 obj={'contract_version':'1.0.0','report_id':'A075_v02152_'+d.name,
 'family':{'catalog_id':'A075','version':'v0.2.15.2','title':'Ruban Newton-Krylov Fourier symbol and native parity','plugin':'generic'},
 'framework':{'name':'SST Falsifier Framework','version':'1.1.2-CANONICAL_FROZEN',
  'verification_status':'SOURCE_SHA256_VERIFIED_NOT_FULL_CERTIFIED',
  'reporter_role':'RENDER_ONLY_NO_SCIENCE_PROMOTION'},
 'research':{'question':'Can Fourier-symbol block preconditioning reduce the genuine gauge-fixed N1280 Newton-Krylov linear residual below 0.02 without modifying Ruban velocity equations?',
  'hypothesis':'A frequency-aware complex 2x2 right preconditioner resolves dominant residual modes left untreated by the legacy FFT smoother.',
  'falsification_criterion':'If the recomputed original-system linear residual exceeds 0.02 or the independent Gauss and gauge gates fail, reject finite-grid root qualification.',
  'scope':'Ruban T(2,3), B0=77/500, delta=1/20, Gamma=2 pi; Newton normal graph and axial phases. This is not 3D Euler and not a physical stability spectrum.'},
 'methods':[
 {'name':'Finite-core relative-equilibrium equation',
  'description':'Four-point composite Gauss-Legendre integration and separate six-point holdout; incompressible unforced inviscid regularized vortex filament proxy.',
  'equations':[{'latex':r'F(y)=P_{\perp}(V_{\delta}[X]-U e_z-\Omega(e_z\times X))',
                'status':'DEFINED','caption':'Two axial phase conditions added to square Newton system.'}]},
 {'name':'Fourier-symbol block preconditioner',
  'description':'Eight deterministic broadband JVP probes estimate complex 2x2 normal-symbol blocks per Fourier frequency k<=128. Tikhonov-damped inverse per block, old FFT on unmodeled modes; both U and Omega are explicit unknowns. No physical equation changed.',
  'equations':[{'latex':r'\widehat{Jv}(k)\approx A_k\widehat v(k),\quad P_k=(A_k^*A_k+\lambda_k^2 I)^{-1}A_k^*',
                'status':'CANDIDATE','caption':'Randomized Fourier local-symbol inverse, not global J inverse.'}]},
 {'name':'Original-system GMRES certificate',
  'description':'Recompute J dy + F using original (unpreconditioned) Jacobian action; report 217 iterations, separate from FFT symbol inverse.',
  'equations':[{'latex':r'J(y)\Delta y=-F(y),\quad r_{\mathrm{lin}}=\frac{\|J\Delta y+F\|_2}{\|F\|_2}',
                'status':'STANDARD','caption':'Threshold r_lin<=0.02 for finite-N diagnostic.'}]},
 {'name':'Independent C++17 and optional hardware interaction kernel',
  'description':'Fixed immutable GL4 source/target arrays. C++ FP64 native sum is independent of Numba; CUDA native double and Intel SYCL float-float require real GPU execution receipts.',
  'equations':[{'latex':r'V_i=\frac{1}{2}\sum_{j=1}^{4N}\frac{\Delta\ell_j\times(X_i-X_j)}{(|X_i-X_j|^2+\delta^2)^{3/2}}',
               'status':'DEFINED','caption':'Biot-Savart interaction only; curvature/binormal local term compared separately.'}]}
 ],
 'evidence':evidence,'runs':runs,'gates':gates,'series':series,
 'conclusion':{'scientific_status':'UNRESOLVED',
  'observed':('N1280 finite-N root: eps=%.9g; r_lin=%.9g, %s GMRES steps; C++ field relative L2 parity verified; GPU not executed.'%(assessment['epsilon_after'],assessment['gmres_true_original_linear_residual'],assessment['gmres_steps'])),
  'unresolved':'Three independent fine grids, native GPU run, full C++/GPU Newton parity, full framework FULL/CERTIFY and correct gauge-fixed continuum spectrum.',
  'next_experiment':'Run native Intel/CUDA on Windows; implement independent full Newton backend; repeat GL4/GL6 Newton roots for N=1536,2048 under same preregistration.',
  'limitations':['Single finite-N candidate only','Symbol preconditioner uses same analytic JVP model as solver','C++ independent parity is interaction-sum-only','Actual GPU unavailable here','E010/Euler v0.4.0 source pinned but Euler dynamics not executed','Report-only output is not scientific certification']},
 'references':[{'key':'Ruban2018','citation':'V. P. Ruban (2018), Long-lived quantum vortex knots, JETP Letters 107, 307-311. DOI:10.1134/S0021364018050120.'},
               {'key':'SaadSchultz1986','citation':'Y. Saad and M. H. Schultz (1986), GMRES: A Generalized Minimal Residual Algorithm for Solving Nonsymmetric Linear Systems, SIAM J. Sci. Stat. Comput. 7(3), 856-869. DOI:10.1137/0907058.'},
               {'key':'TrefethenBau1997','citation':'L. N. Trefethen and D. Bau III (1997), Numerical Linear Algebra, SIAM, ISBN 9780898713619.'}],
 'raw_source':{'scientific_assessment':assessment,'note':'FULL RESULT LEDGERS PRESERVED IN RUN DIRECTORY; no framework certification'},
 'report_options':{'include_contract_appendix':True,'language':'nl','title':'A075-v0.2.15.2 Fourier-symbol Newton Krylov - Falsifier Report'}}
 contract=d/'report_contract.json';contract.write_text(json.dumps(obj,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
 return contract

def render(run_dir,app07_root):
 p=create(run_dir);app=Path(app07_root)
 expected=ROOT/'reporting/report_contract_v1.schema.json';schema=app/'app07/schemas/report_contract_v1.schema.json'
 if not schema.is_file() or sh(schema)!=sh(expected):raise RuntimeError('APP07_SCHEMA_MISMATCH')
 sys.path.insert(0,str(app))
 from app07 import render_contract,validate_contract
 validate_contract(load(p));r=render_contract(p,p.parent/'app07_report',engine='pdflatex')
 assert r['report_pdf'] and r['contract_pdf']
 print(json.dumps({'report_pdf':r['report_pdf'],'contract_pdf':r['contract_pdf'],
    'scientific_certification':False,'report_only':True},indent=2));return r

def main():
 p=argparse.ArgumentParser();p.add_argument('--run-dir',required=True);p.add_argument('--app07-root');a=p.parse_args()
 wb=Path(os.getenv('SST_WORKBENCH_ROOT','C:/workspace/projects/SST-Workbench'))
 base=a.app07_root or os.getenv('SST_APP07_ROOT') or str(wb/'05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer/app_07-v0.2.0')
 render(a.run_dir,base);return 0
if __name__=='__main__':raise SystemExit(main())
