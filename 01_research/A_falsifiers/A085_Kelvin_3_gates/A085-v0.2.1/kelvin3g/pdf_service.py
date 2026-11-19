"""SST app_07 v0.2.0 report-contract adapter with truthful gate status.

Does not certify research. Imports only source-owned results; no invented plots.
"""
from __future__ import annotations
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
from .bridge import digest,paths_from_env

ROOT=Path(__file__).resolve().parents[1]

def contract_for_analysis(a, *, source_path='',preflight=None):
    rows=[];evidence=[]
    for source_id,el in a.get('evidence',{}).items():
        evidence.append({'id':'EV_'+source_id.upper(),'kind':'euler_data_or_force_measurement','origin':el['path'],
                         'sha256':el['sha256'],'verification':'VERIFIED_LOCAL_SHA256',
                         'note':'Source file hash verified, model physics NOT certified'})
    evidence.append({'id':'EV_GATE_ANALYSIS','kind':'analysis_output','origin':str(source_path or 'in-memory analysis'),
                     'sha256':digest(source_path) if source_path else None,
                     'verification':'VERIFIED_LOCAL_SHA256' if source_path else 'NOT_VERIFIED'})
    for backend in ('reference','arc'):
        if backend in a.get('evidence',{}):
            rows.append({'id':'K3G_'+backend,'backend':a['backend_paths'][backend],
                         'status':'COMPLETED_EXPLORATORY','evidence_refs':['EV_'+backend.upper()],
                         'note':'Scientific GPU DD32 Euler parity absent; provider precision is recorded exactly'})
    if not rows:rows=[{'id':'NO_EULER_RUN','backend':'NONE','status':'NOT_EXECUTED','evidence_refs':[],'note':'No physical Euler fields measured'}]
    gates=[]
    names={'K01':'Repeated-encounter internal cascade','K02':'Finite-core profile matching','K03':'Far-field orientation universality'}
    for gate,name in names.items():
        g=a.get(gate,{});status=g.get('status','BLOCKED')
        refs=['EV_GATE_ANALYSIS'] if source_path else []
        gates.append({'id':gate,'question':name,'status':status,'evidence_refs':refs,'justification':g.get('reason','No actual source-measured evidence')})
    gates.append({'id':'P_DD32_EULER','question':'GPU computes the actual Euler PDE with full double-double precision',
       'status':'BLOCKED','evidence_refs':['EV_GATE_ANALYSIS'] if source_path else [],
       'justification':'ETRG v0.4.0 Arc does FP32/complex64 Euler FFT; DD32 only applies to tracer coordinates. Full DD32 Euler cannot be promoted.'})
    evidence_ids={e['id'] for e in evidence}
    if preflight and Path(preflight).is_file():
        evidence.append({'id':'EV_SOURCE_PREFLIGHT','kind':'technical_manifest','origin':str(Path(preflight).resolve()),
                        'sha256':digest(preflight),'verification':'VERIFIED_LOCAL_SHA256',
                        'note':'Technical source verification only'})
    contract={
      'contract_version':'1.0.0','report_id':'A085-v0.2.1-report',
      'family':{'catalog_id':'A085','version':'v0.2.1','title':'Kelvin Three Gates - Ruban Euler carrier falsification','plugin':'generic'},
      'framework':{'name':'SST Falsifier Framework','version':'1.1.2','verification_status':
          'CANONICAL_FROZEN_SOURCE_REFERENCE; this host may not have verified installed framework; instance FREEZE/CERTIFY NOT_EXECUTED',
          'reporter_role':'RENDER_ONLY_NO_SCIENCE_PROMOTION'},
      'research':{'question':'Does a free Ruban T(2,3) Euler vortex retain intrinsic energy, match its finite core and produce a universal orientation-independent far-field force?',
          'hypothesis':'Three distinct, independently falsifiable dynamical properties, not derived from topology alone',
          'falsification_criterion':'K01: repeated non-dissipative encounter cascade; K02: convergent local tube matching; K03: universal nonzero r^-2 force with vanishing orientation dispersion',
          'scope':'Incompressible inviscid periodic Euler diagnostic for a PINNED isolated Ruban seed. No certified encounter series or physical force in current source.'},
      'methods':[
        {'name':'K01 spectral cascade','description':'Physical wave-number cutoff fixed under grid refinement. Not proof of localized Kelvin mode energy.',
          'equations':[{'latex':r'\eta_{\mathrm{UV}}(t)=\frac{\sum_{|\mathbf{k}|>k_*}|\widehat{\mathbf{u}}(\mathbf{k},t)|^2}{\sum_{\mathbf{k}\neq0}|\widehat{\mathbf{u}}(\mathbf{k},t)|^2}',
                        'status':'DEFINED'}]},
        {'name':'K02 core continuity','description':'Smooth finite-core distribution has no sharp physical edge; fitted one-sided extrapolations are exploratory only.',
          'equations':[{'latex':r'\epsilon_{\mathrm{match}}=\frac{|v_{\theta}^{-}(a)-v_{\theta}^{+}(a)|}{\max(|v_{\theta}^{-}(a)|,|v_{\theta}^{+}(a)|)}','status':'DEFINED'}]},
        {'name':'K03 orientation response','description':'Requires independently measured radial force rather than cross-energy gradient proxy.',
          'equations':[{'latex':r'\epsilon_{\mathrm{orient}}(d)=\frac{\mathrm{std}_{R_1,R_2}F_r}{|\langle F_r\rangle|}',
                        'status':'DEFINED'}]},
      ],'evidence':evidence,'runs':rows,'gates':gates,
      'conclusion':{'scientific_status':a.get('overall_scientific_status','NOT_EVALUATED') if a.get('overall_scientific_status','NOT_EVALUATED') in ('DEVELOPMENT','UNRESOLVED','NOT_EVALUATED','BLOCKED') else 'UNRESOLVED',
        'observed':('Exploratory source-pinned Euler velocity snapshots and seed checks; no physical Kelvin certification.' if ('reference' in a.get('evidence',{}) and 'arc' in a.get('evidence',{})) else 'Only source-backed Ruban seed geometry, analytic controls and technical contract checks; no Euler scientific execution here.'),
         'unresolved':'Repeated encounters; material vortex tube; true GPU DD32 Euler; free-space physical force; spatial/time/core/box convergence; official Framework FREEZE/FULL/CERTIFY.',
         'next_experiment':'Implement a full-field GPU DD32 Euler solver, collect independently converged repeated Ruban encounters and physical impulse/pressure forces.',
         'limitations':['A075 Ruban torus minor radius 0.154 is not vortex core width.',
                        'Ruban analytic seed omits unpublished perturbation.',
                        'Original Euler GPU PDE is FP32; DD32 applies only to tracer addition.',
                        'PDF reports cannot validate physical claims.']},
      'references':[
        {'key':'Thomson1884','citation':'W. Thomson, Steps Towards a Kinetic Theory of Matter, British Association, Montreal (1884), reprinted 1889, DOI:10.1017/CBO9780511997242.010.'},
        {'key':'Ruban2018','citation':'V. P. Ruban, Long-lived quantum vortex knots, JETP Letters 107, 307-311 (2018), DOI:10.1134/S0021364018050120.'},
        {'key':'Saffman1992','citation':'P. G. Saffman, Vortex Dynamics, Cambridge University Press (1992), DOI:10.1017/CBO9780511624063.'}],
      'raw_source':{'analysis_schema':a.get('schema'),'upstream_precision':a.get('precision',{}), 'registry_verification':'PENDING_LOCAL_CANONICAL_REGISTRY_CHECK'},
      'report_options':{'title':'Kelvin Three Gates - Ruban Euler evidence audit','language':'nl','include_contract_appendix':True}
    }
    if a.get('K01',{}).get('reference',{}).get('eta_uv'):
        vals=a['K01']['reference']['eta_uv']
        t=a['K01']['reference'].get('time',a.get('sample_time',list(range(len(vals)))))
        if len(t)!=len(vals):t=list(range(len(vals)))
        contract['series']=[{'name':'Observed reference spectral UV fraction (diagnostic)',
            'x':[float(x) for x in t],'y':[float(x) for x in vals],
            'x_label':'time (solver units)','y_label':'eta_UV','source_evidence':'EV_REFERENCE',
            'note':'Not localized intrinsic mode energy and not a repeated encounter cascade'}]
    return contract

def render(contract_path,output_dir,engine='pdflatex'):
    app=paths_from_env()['app07'];p=Path(contract_path).resolve();out=Path(output_dir).resolve()
    if not (app/'app07/__main__.py').is_file():raise FileNotFoundError('APP07_v0.2.0_SOURCE_NOT_AVAILABLE')
    if out.exists() and any(out.iterdir()):raise FileExistsError('REPORT_OUTPUT_MUST_BE_NEW_OR_EMPTY')
    env=os.environ.copy();env['PYTHONPATH']=str(app)+os.pathsep+env.get('PYTHONPATH','')
    subprocess.run([sys.executable,'-m','app07','validate','--contract',str(p)],cwd=str(app),env=env,check=True)
    subprocess.run([sys.executable,'-m','app07','render','--contract',str(p),'--out',str(out),'--engine',engine],cwd=str(app),env=env,check=True)
    return out

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    x=sub.add_parser('contract');x.add_argument('--analysis',required=True);x.add_argument('--out',required=True);x.add_argument('--preflight')
    x=sub.add_parser('render');x.add_argument('--contract',required=True);x.add_argument('--out',required=True);x.add_argument('--engine',choices=['pdflatex','lualatex','none'],default='pdflatex')
    args=p.parse_args(argv)
    try:
        if args.command=='contract':
            src=Path(args.analysis).resolve();out=Path(args.out).resolve()
            if out.exists():raise FileExistsError('CREATE_ONLY_REPORT_CONTRACT')
            a=json.loads(src.read_text())
            obj=contract_for_analysis(a,source_path=str(src),preflight=args.preflight)
            out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
            print(f'CONTRACT_WRITTEN {out}')
        elif args.command=='render':print('APP07_REPORT',render(args.contract,args.out,args.engine))
    except Exception as exc:
        print(f'BLOCKED {type(exc).__name__}: {exc}',file=sys.stderr);return 3
    return 0
if __name__=='__main__':raise SystemExit(main())
