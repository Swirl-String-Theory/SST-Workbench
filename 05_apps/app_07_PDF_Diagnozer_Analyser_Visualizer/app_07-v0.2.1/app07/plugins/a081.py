"""A081 (stochastic saturation) result-ledger -> future Framework report contract.

Copies statuses exactly and never fits a missing Q(t) dataset.
"""
from __future__ import annotations
from pathlib import Path
import json,hashlib
from ..api import canonical_json,validate_contract,ContractError

STATUS_MAP={'BLOCKED':'BLOCKED','NOT_EVALUABLE':'NOT_EVALUABLE','NOT_EXECUTED':'NOT_EXECUTED','NOT_EVALUATED':'NOT_EVALUATED','PASS':'PASS','FAIL':'FAIL','UNRESOLVED':'UNRESOLVED'}

def build_contract(ledger_path, output_path):
    src=Path(ledger_path).expanduser().resolve()
    obj=json.loads(src.read_text(encoding='utf-8'))
    if obj.get('schema')!='SST-STOCHASTIC-SATURATION-EULER-2':
        raise ContractError('A081_EXPECTED_LEDGER_SCHEMA_SST_STOCHASTIC_SATURATION_EULER_2')
    ss=hashlib.sha256(src.read_bytes()).hexdigest()
    ev_id='original_a081_result_ledger'
    gates=[]
    for key,value in obj.get('gates',{}).items():
        status=STATUS_MAP.get(value)
        if status is None:raise ContractError('UNKNOWN_A081_GATE_STATUS: '+key+' = '+str(value))
        gates.append({'id':key,'status':status,'question':key.replace('_',' '),
                     'evidence_refs':[ev_id] if status in ('PASS','FAIL','BLOCKED','NOT_EVALUABLE') else [],
                     'justification':('Status declared by source result_ledger.json; no independent rerun. ' +
                        (str(obj.get('run_errors',{})) if status=='BLOCKED' else ''))})
    fw=obj.get('source',{}).get('framework',{})
    conf=obj.get('configuration',{})
    cpu_status='PASS' if obj.get('gates',{}).get('G1_ACTUAL_PY_EULER')=='PASS' else 'NOT_EXECUTED'
    gpu_status='PASS' if obj.get('gates',{}).get('G2_ACTUAL_GPU_EULER')=='PASS' else 'BLOCKED'
    # No time series in the provided source ledger => no candidate fit.
    c={
        'contract_version':'1.0.0','report_id':'A081-'+obj.get('version','unknown').replace('v','v')+'-ledger-audit',
        'family':{'catalog_id':'A081','version':obj.get('version','unknown'),
                  'title':'Stochastic Saturation: candidate fit and independent Euler validity',
                  'plugin':'a081_stochastic_saturation', 'source_path':str(src)},
        'framework':{'name':'SST Canonical Falsifier Framework','version':str(fw.get('version','UNKNOWN')),
                     'verification_status':'SOURCE_LEDGER_ONLY; OFFICIAL_CERTIFY_NOT_EXECUTED',
                     'reporter_role':'RENDER_ONLY_NO_SCIENCE_PROMOTION',
                     'manifest_sha256':fw.get('package_manifest_sha256'),
                     'instance_id':None},
        'research':{'question':'Does the dimensionless relative length change of a passively advected closed Ruban marker loop exhibit independently predictable stochastic saturation under a converged Euler flow, beyond simpler null models?',
                    'hypothesis':'A saturation candidate may outperform zero, linear and quadratic alternatives on held-out data.',
                    'falsification_criterion':'Reject or leave unresolved when held-out predictive evidence, repeated interactions, valid actual GPU parity, material-tube identification or convergence prerequisites are absent.',
                    'scope':'Marker length is not an electrically charged quantity, a material vortex core or a direct particle-energy measurement.'},
        'methods':[
          {'name':'Normalized marker-length observable','description':'Defined marker-length statistic; not a physical electric charge.',
           'equations':[{'latex':r'Q(t)=\frac{L_{\mathrm{markers}}(t)-L_{\mathrm{markers}}(0)}{L_{\mathrm{markers}}(0)}',
                         'status':'DEFINED','caption':'Dimensionless; only valid when initial marker length is positive.'}]},
          {'name':'Saturation candidate','description':'Candidate statistical model to compare only after independent data and predefined validation gates.',
           'equations':[{'latex':r'Q_{\mathrm{sat}}(t)=Q_{\infty}\left(1-e^{-t/\tau}\right)',
                         'status':'CANDIDATE','caption':'Parameters are not supplied/fitted by this source ledger.'}]},
          {'name':'Alternative-model selection','description':'Use chronological held-out predictive error and finite-sample Akaike correction once sufficient actual time-series samples are available.',
           'equations':[{'latex':r'\mathrm{AICc}=2k-2\ln\widehat{\mathcal L}+\frac{2k(k+1)}{n-k-1}',
                         'status':'STANDARD','caption':'Requires n > k+1 and a specified likelihood.'}]}
        ],
        'evidence':[{'id':ev_id,'kind':'A081_RESULT_LEDGER_JSON','origin':str(src),'sha256':ss,
                     'verification':'VERIFIED_LOCAL_SHA256','note':'Local byte hash of supplied ledger only; not independent verification of upstream physics.'}],
        'runs':[{'id':'A081_python_reference','backend':'Python/NumPy Euler','status':cpu_status,
                 'configuration':conf,'metrics':{},'evidence_refs':[ev_id] if cpu_status=='PASS' else [],
                 'note':'Source ledger claims full Python Euler execution.'},
                {'id':'A081_gpu_requested','backend':conf.get('gpu_requested','gpu'), 'status':gpu_status,
                 'configuration':{'requested':conf.get('gpu_requested'),'precision':conf.get('cuda_precision')},
                 'metrics':{},'evidence_refs':[ev_id] if gpu_status=='PASS' else [],
                 'note':'Source ledger reports: '+str(obj.get('run_errors',{}).get('gpu_run','no execution evidence'))}],
        'gates':gates,
        'conclusion':{'scientific_status':obj.get('physical_status','NOT_EVALUATED'),
                      'observed':'The source ledger reports a pinned source/framework path and a successfully executed Python Euler reference.',
                      'unresolved':'No successful CUDA or Intel Arc GPU run is attested in this ledger, no backend parity, no saturation time-series, and no convergence or model comparison.',
                      'next_experiment':'Execute an actual GPU Euler evolution matched to the pinned CPU reference, then acquire time-series observations, events and independent held-out model comparisons.',
                      'limitations':['Only A081 summary ledger supplied; underlying raw GPU fields and time-series absent.',
                        'No source-hash re-verification against the original workbench was performed by the reporting service.',
                        'The A081 marker loop is not automatically a material vortex tube.',
                        'Framework 1.2.0 API is a proposed integration contract, not an installed/runtime-tested framework.']},
        'references':[
          {'key':'HurvichTsai1989','citation':'C. M. Hurvich and C.-L. Tsai (1989), Regression and time series model selection in small samples, Biometrika 76(2), 297--307. DOI: 10.1093/biomet/76.2.297.'},
          {'key':'Saffman1992','citation':'P. G. Saffman (1992), Vortex Dynamics, Cambridge University Press. DOI: 10.1017/CBO9780511624063.'}],
        'series':[], 'raw_source':obj,
        'report_options':{'include_contract_appendix':True,'language':'en','title':'A081 Stochastic Saturation - Falsifier Evidence Report'}}
    validate_contract(c)
    dst=Path(output_path).expanduser().resolve();dst.parent.mkdir(parents=True,exist_ok=True)
    if dst.exists():raise ContractError('CONTRACT_OUTPUT_ALREADY_EXISTS: '+str(dst))
    dst.write_text(canonical_json(c),encoding='utf-8')
    return dst
