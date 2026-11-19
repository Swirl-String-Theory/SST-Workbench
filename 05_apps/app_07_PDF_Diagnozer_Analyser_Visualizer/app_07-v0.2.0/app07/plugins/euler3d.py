"""Translates the EXISTING Euler3D report summary (not arrays) into a generic report contract.

The complete v0.1.0 Euler paper remains available through python -m euler_diagnoser.
"""
from __future__ import annotations
import hashlib,json
from pathlib import Path
from ..api import validate_contract,canonical_json,ContractError

MAP={'PASS':'PASS','BLOCKED':'BLOCKED','NOT_EXECUTED':'NOT_EXECUTED','UNRESOLVED':'UNRESOLVED'}

def build_contract(summary_path, output_path):
    src=Path(summary_path).expanduser().resolve()
    raw=json.loads(src.read_text(encoding='utf-8'))
    if raw.get('schema')!='SST-EULER-DIAGNOSER-0.1.0':raise ContractError('EXPECTED_LEGACY_EULER_ANALYSIS_SUMMARY')
    sh=hashlib.sha256(src.read_bytes()).hexdigest()
    gates=[]
    for k,v in raw.get('scientific_gates',{}).items():
        status=next((x for x in ('PASS','BLOCKED','NOT_EXECUTED','UNRESOLVED') if v==x or v.startswith(x+'_')), 'SCREENING')
        gates.append({'id':k,'question':k.replace('_',' '),'status':status,
            'evidence_refs':['legacy_analysis_summary'] if status=='PASS' else [],
            'justification':'Inherited unaltered from v0.1.0 analysis_summary.json as '+str(v)})
    c={'contract_version':'1.0.0','report_id':'Euler3D-posthoc-summary-'+sh[:12],
       'family':{'catalog_id':'05_006','version':'legacy Euler3D summary','title':'Ruban T(2,3) finite-core Euler evidence','plugin':'euler3d','source_path':str(src)},
       'framework':{'name':'Existing Euler3D reporting pipeline','version':'0.1.0','verification_status':'LEGACY_REPORT_SUMMARY_ONLY',
                    'reporter_role':'RENDER_ONLY_NO_SCIENCE_PROMOTION','instance_id':None,'manifest_sha256':None},
       'research':{'question':'Under independent spatial, temporal, core, box and energy-identity convergence, does a localized knotted Euler vorticity tube preserve its topology and have a reproducible energy?',
           'hypothesis':'The Ruban finite-core knotted initial field may have reproducible Euler evolution in free space.',
           'falsification_criterion':'If controlled convergences or material tracking fail, reject the corresponding physical claim.',
           'scope':'Historical post-hoc Euler3D diagnostics; no source kernels rerun.'},
       'methods':[{'name':'Euler vorticity transport','description':'Inviscid incompressible 3D Euler.',
            'equations':[{'latex':r'\partial_t\boldsymbol\omega=\nabla\times(\mathbf u\times\boldsymbol\omega),\quad\nabla\cdot\mathbf u=0',
                          'status':'STANDARD'}]}],
       'evidence':[{'id':'legacy_analysis_summary','kind':'POSTHOC_JSON','origin':str(src),
                     'sha256':sh,'verification':'VERIFIED_LOCAL_SHA256'}],
       'runs':[], 'gates':gates,
       'conclusion':{'scientific_status':'UNRESOLVED','observed':f"Legacy Euler report indexes {raw.get('run_count','unknown')} runs, {raw.get('completed_count','unknown')} complete; provider and numerical diagnostics may be present.",
           'unresolved':'Finite-core material dynamics, true convergence and energy closure unproven.',
           'next_experiment':'Independent fixed-physics spatial/temporal/core/box Euler convergence; re-evaluate full field arrays.',
           'limitations':['A legacy summary is not equivalent to raw 3D-field reanalysis.']},
       'references':[{'key':'Saffman1992','citation':'P. G. Saffman (1992), Vortex Dynamics, Cambridge University Press. DOI 10.1017/CBO9780511624063.'}],
       'series':[], 'raw_source':raw,
       'report_options':{'include_contract_appendix':True,'language':'en','title':'Euler3D contract and legacy summary'}}
    validate_contract(c)
    dst=Path(output_path).expanduser().resolve();dst.parent.mkdir(parents=True,exist_ok=True)
    if dst.exists():raise ContractError('CONTRACT_OUTPUT_ALREADY_EXISTS')
    dst.write_text(canonical_json(c),encoding='utf-8')
    return dst
