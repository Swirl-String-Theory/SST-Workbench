"""Separate A054 diagnostic FULL lane; does not modify the parent freeze or registry."""
from pathlib import Path
import argparse, datetime as dt, hashlib, importlib.util, json, math, os, platform, subprocess, sys, traceback, uuid, zipfile

HERE=Path(__file__).resolve().parent
DEFAULT_WB=Path(r'C:\workspace\projects\SST-Workbench')
APP_REL=Path('05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer/app_07-v0.2.1')

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def clean(x):
    if isinstance(x,float) and not math.isfinite(x): return None
    if isinstance(x,dict): return {str(k):clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return [clean(v) for v in x]
    return x

def write(p,x):
    p=Path(p); tmp=p.with_name(p.name+'.tmp'); tmp.write_text(json.dumps(clean(x),indent=2,ensure_ascii=True,allow_nan=False)+'\n',encoding='utf-8'); tmp.replace(p)

def req(c,msg):
    if not c: raise RuntimeError(msg)

def locate(wb,explicit):
    if explicit: p=Path(explicit).resolve()
    else:
        hits=[p for p in (wb/'01_research').rglob('A054-v0.6.0') if (p/'admission/MEMBER_BINDING.json').is_file()]
        req(len(hits)==1,'Expected exactly one A054-v0.6.0 instance; use --instance PATH')
        p=hits[0].resolve()
    req(p.name=='A054-v0.6.0' and p.parents[3]==wb,'Parent instance location/version mismatch')
    return p

def check_patch():
    manifest=read(HERE/'PATCH_MANIFEST.json')
    for r in manifest['files']: req(sha(HERE/r['path'])==r['sha256'],'Patch file hash mismatch: '+r['path'])
    return manifest

def preflight(root,wb):
    sys.path.insert(0,str(root))
    from a054_state.migration import qualified_framework,verify_protocol
    from a054_state.admission import validate_manifest
    from a054_state.commitment import compute_implementation_bundle,expected_commitment
    req(sha(root/'experiment/pipeline.py')==(HERE/'PARENT_PIPELINE_SHA256.txt').read_text().strip(),'Parent pipeline bytes differ from patch base')
    fw=qualified_framework(root); proto=verify_protocol(root)
    actual,_=compute_implementation_bundle(root)
    req(actual==expected_commitment(root),'Parent scientific implementation commitment mismatch')
    manifest=root/'admission/CROSS_CARRIER_MANIFEST.json'; binding=read(root/'admission/MEMBER_BINDING.json')
    req(binding['manifest_sha256']==sha(manifest) and binding['member_contract_sha256']==sha(root/'cross_falsifier_contract.json'),'Member binding mismatch')
    admitted=validate_manifest(manifest,wb,read(root/'admission/RUNTIME_PINS.json'))
    req(len(admitted['manifest']['carriers'])==binding['selected_carriers']==5,'Expected frozen five-carrier scope')
    from sst_falsifier.source_registry import assert_source_contract,resolve_source_contract
    expected=assert_source_contract(root/'source_contract.json'); resolved=resolve_source_contract(root/'source_contract.json',root=wb)
    req(len(expected['sources'])==len(resolved['sources']),'Source count mismatch')
    for e,a in zip(expected['sources'],resolved['sources']): req(a['exists'] and a.get('sha256')==e['raw_sha256'],'Source contract hash mismatch')
    os.environ['SST_WORKBENCH_ROOT']=str(wb);os.environ['SST_CROSS_CARRIER_MANIFEST']=str(manifest)
    return fw,proto,actual,admitted,resolved

def gate_rows(raw):
    rows=raw.get('records',[])
    if isinstance(rows,dict): return [dict(v,gate_id=k) for k,v in rows.items()]
    return rows

def report_contract(root,out):
    science=read(root/'science_contract.json'); cfg=read(root/'configs/full.json'); plan=read(root/'gate_plan.json')
    raw=read(out/'GATE_LEDGER.json') if (out/'GATE_LEDGER.json').exists() else {'records':[]}
    ledger={r.get('gate_id',r.get('id')):r for r in gate_rows(raw)}
    evidence=[]
    for name in ['PATCH_FREEZE.json','SOURCE_MANIFEST.json','GATE_LEDGER.json','A054_IMPLEMENTATION_VERIFICATION.json','E013_CAMPAIGN_BINDING.json','A054_SOURCE_ADMISSION.json','NATIVE_PARITY.json','A054_STATE_SELECTION_RESULTS.jsonl','A054_PROVIDER_CONVERGENCE.json','A054_CLASSIFICATION.json','BACKEND_MANIFEST.json','RUN_ERROR.json','RUN_SUMMARY.json','DEPENDENCY_CAVEATS.json']:
        p=out/name
        if p.is_file(): evidence.append({'id':name,'kind':'run artifact','origin':name,'sha256':sha(p),'verification':'VERIFIED_LOCAL_SHA256','note':'Byte identity only; not independent physics certification.'})
    for name in ['science_contract.json','gate_plan.json','configs/full.json']:
        evidence.append({'id':name.replace('/','.'),'kind':'parent protocol','origin':str(root/name),'sha256':sha(root/name),'verification':'VERIFIED_LOCAL_SHA256'})
    eids={e['id'] for e in evidence}; gates=[]
    valid={'PASS','FAIL','BLOCKED','NOT_EXECUTED','NOT_EVALUABLE','UNRESOLVED','SCREENING','NOT_EVALUATED'}
    for g in plan['gates']:
        gid=g['gate_id']; r=ledger.get(gid,{})
        st=r.get('status','NOT_EXECUTED'); execution=r.get('execution_status')
        if st not in valid: st='NOT_EXECUTED' if st in ('DEFERRED','NOT_APPLICABLE') else 'UNRESOLVED'
        if execution=='NOT_EXECUTED' and st!='PASS': st='NOT_EXECUTED'
        reason=r.get('reason') or ('Not executed; see run summary.' if not r else 'See exact original gate ledger.')
        refs=['GATE_LEDGER.json'] if 'GATE_LEDGER.json' in eids and r else ['RUN_SUMMARY.json'] if 'RUN_SUMMARY.json' in eids else []
        gates.append({'id':gid,'question':g['question'],'status':st,'justification':str(reason),'evidence_refs':refs})
    rows=[]; f=out/'A054_STATE_SELECTION_RESULTS.jsonl'
    if f.exists():
        for line in f.read_text(encoding='utf-8').splitlines():
            try: rows.append(json.loads(line))
            except json.JSONDecodeError: break # interrupted last line stays in the source artifact
    series=[]
    for r in rows:
        hist=r.get('history',[]); ident=str(r.get('static_seed_id','unknown'))
        for key,label in [('energy','Constrained energy'),('stationarity','Stationarity')]:
            h=[(q.get('iteration'),q.get(key)) for q in hist if isinstance(q.get('iteration'),(int,float)) and isinstance(q.get(key),(int,float)) and math.isfinite(q[key])]
            if len(h)>=2: series.append({'name':label+' / '+ident,'x':[q[0] for q in h],'y':[q[1] for q in h],'x_label':'Selector iteration','y_label':label+' (dimensionless)','source_evidence':f.name})
    runs=[]
    for r in rows:
        metric={k:r[k] for k in ['initial_energy','final_energy','final_stationarity','stationary','ringdown_bounded','hessian_fd_converged','termination_reason'] if k in r}
        runs.append({'id':str(r['static_seed_id']),'backend':'Python/NumPy FP64','status':'UNRESOLVED' if 'error' in r or not r.get('optimizer_numerically_resolved',False) else 'COMPLETED_EXPLORATORY','metrics':metric,'evidence_refs':[f.name],'note':str(r.get('error','FULL selector; reduced dimensionless diagnostic'))})
    for gid,backend in [('G5','C++/pybind11 FP64'),('G6','SYCL/DD32 GPU')]:
        g=next(x for x in gates if x['id']==gid); st=g['status']; runs.append({'id':gid+'-backend','backend':backend,'status':st if st in ('PASS','FAIL','BLOCKED','NOT_EXECUTED','UNRESOLVED') else 'UNKNOWN','evidence_refs':g['evidence_refs'],'note':g['justification']})
    summary=read(out/'RUN_SUMMARY.json'); status='UNRESOLVED' if rows else 'BLOCKED'
    return clean({'contract_version':'1.0.0','report_id':out.name,'family':{'catalog_id':'A054','version':'v0.6.0 + FULL diagnostic patch 1','title':'A054 — FULL state-selection diagnostic','plugin':'generic','source_path':str(root)},'framework':{'name':'SST Falsifier Framework','version':'1.0.10','verification_status':summary.get('preflight_status','NOT VERIFIED'),'reporter_role':'RENDER_ONLY_NO_SCIENCE_PROMOTION','manifest_sha256':sha(root/'FRAMEWORK_SOURCE_PIN.json')},'research':{'question':science['research_question'],'hypothesis':science['null_hypothesis']+' / '+science['alternative_hypothesis'],'falsification_criterion':' '.join(x['criterion'] for x in science['falsification_criteria']),'scope':'FULL numerical profile on the five pinned admission carriers only. No mass reveal, registry promotion or A057 handoff.'},'methods':[{'name':e['id']+' '+e['purpose'],'description':e['dimensional_check'],'equations':[{'latex':e['latex'],'status':'DEFINED','caption':e['purpose']}]} for e in science['equations']],'evidence':evidence,'runs':runs,'gates':gates,'conclusion':{'scientific_status':status,'observed':f'{len(rows)} recorded carrier results. Execution: '+summary['execution_status'],'unresolved':'One provider per admitted topology; FULL confirmation topology 6_2 absent; no fresh GPU adapter. Gate verdicts are diagnostic.','next_experiment':'Qualify independently sourced E011/E013 provider coverage and a fresh GPU adapter under a separate preregistration.','limitations':['Reduced dimensionless Hamiltonian and ringdown, not full Euler dynamics.','Historical source pins retained; separate diagnostic patch freeze, not framework science FREEZE.']},'references':[{'key':'A054','citation':'O. Iskandarani (2026), A054-v0.6.0 science contract and gate plan.'}],'series':series,'raw_source':{'gate_ledger':raw,'run_summary':summary,'full_config':cfg,'carrier_rows':rows,'native_parity':read(out/'NATIVE_PARITY.json') if (out/'NATIVE_PARITY.json').exists() else None,'provider_convergence':read(out/'A054_PROVIDER_CONVERGENCE.json') if (out/'A054_PROVIDER_CONVERGENCE.json').exists() else None},'report_options':{'include_contract_appendix':True,'language':'en'}})

def render(root,out,app,engine):
    contract=out/'report_contract.json'; write(contract,report_contract(root,out))
    request=out/'report_request.json'; response=out/'report_response.json'; report_dir=out/'app07_report'
    write(request,{'api_version':'1.0.0','action':'render','contract_path':str(contract),'output_directory':str(report_dir),'engine':engine})
    env=os.environ.copy();env['PYTHONPATH']=str(app)
    with (out/'APP07_RENDER.log').open('w',encoding='utf-8') as log:
        r=subprocess.run([sys.executable,'-B','-m','app07','request','--json',str(request),'--response',str(response)],cwd=app,env=env,stdout=log,stderr=subprocess.STDOUT)
    req(r.returncode==0 and response.is_file(),'app07 failed; inspect APP07_RENDER.log')
    ans=read(response); req(ans['status']=='PASS' and ans['scientific_certification'] is False,'app07 did not generate PDF')
    req(ans['contract_sha256']==sha(contract),'app07 contract hash mismatch')
    result=read(report_dir/'REPORT_RESULT.json'); req(result['source_contract_sha256']==sha(contract) and result['framework_certification_performed'] is False,'app07 result mismatch')
    for name in ['report.pdf','contract.pdf']:
        p=report_dir/name;req(p.is_file() and p.read_bytes()[:5]==b'%PDF-','missing/invalid '+name)
    req(sha(report_dir/'report_contract.json')==sha(contract),'app07 copied contract differs')
    return {'status':'PASS','report_sha256':sha(report_dir/'report.pdf'),'contract_pdf_sha256':sha(report_dir/'contract.pdf'),'contract_sha256':sha(contract)}

def archive(out):
    manifest=out/'OUTPUT_MANIFEST.json'
    files=[{'path':p.relative_to(out).as_posix(),'size':p.stat().st_size,'sha256':sha(p)} for p in sorted(out.rglob('*')) if p.is_file() and p!=manifest]
    write(manifest,{'schema':'A054-DIAGNOSTIC-OUTPUT-1','files':files})
    dest=out.with_suffix('.zip'); req(not dest.exists(),'archive already exists')
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
        for row in files: z.write(out/row['path'],row['path'])
        z.write(manifest,manifest.name)
    with zipfile.ZipFile(dest) as z:
        req(z.testzip() is None,'ZIP CRC failure')
        for row in files: req(hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256'],'ZIP hash mismatch')
    dest.with_suffix('.zip.sha256').write_text(sha(dest)+'  '+dest.name+'\n',encoding='ascii')
    return dest

def main():
    p=argparse.ArgumentParser();p.add_argument('--workbench',type=Path,default=DEFAULT_WB);p.add_argument('--instance');p.add_argument('--app07',type=Path);p.add_argument('--engine',choices=['pdflatex','lualatex'],default='pdflatex');p.add_argument('--preflight-only',action='store_true');a=p.parse_args()
    wb=a.workbench.resolve(); root=locate(wb,a.instance);app=(a.app07 or wb/APP_REL).resolve()
    check_patch(); req((app/'app07/schemas/report_contract_v1.schema.json').is_file(),'app07 v0.2.1 missing; use --app07 PATH')
    req(sha(app/'app07/schemas/report_contract_v1.schema.json')==(HERE/'APP07_SCHEMA_SHA256.txt').read_text().strip(),'app07 schema changed')
    for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']: os.environ[k]='1'
    fw,proto,actual,admitted,sources=preflight(root,wb)
    if a.preflight_only: print('PASS: parent source pins, five carriers, framework and app07 schema. No science executed.');return 0
    from sst_falsifier.gates import GateLedger,load_gate_plan
    from sst_falsifier.output_policy import instance_lock
    import numpy as np
    rid='A054_FULL_'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8]
    out=root.parent/'diagnostic_full_app07'/rid;out.mkdir(parents=True,exist_ok=False)
    summary={'run_id':rid,'profile':'FULL','scope':'five pinned admission carriers','preflight_status':'Parent migration protocol and implementation verified; separate diagnostic freeze','execution_status':'STARTED','scientific_status_promoted':False,'pilot_validated':False,'full_campaign_released':False,'reveal_allowed':False,'a057_handoff_allowed':False,'gpu_executed':False}
    with instance_lock(root):
        write(out/'PATCH_FREEZE.json',{'patch_manifest_sha256':sha(HERE/'PATCH_MANIFEST.json'),'parent_migration_protocol_sha256':proto['bundle_sha256'],'parent_implementation_sha256':actual,'full_config_sha256':sha(root/'configs/full.json'),'carrier_manifest_sha256':sha(root/'admission/CROSS_CARRIER_MANIFEST.json'),'app07_schema_sha256':sha(app/'app07/schemas/report_contract_v1.schema.json'),'provider_counts':admitted['provider_counts'],'python':sys.version,'platform':platform.platform(),'numpy':np.__version__})
        write(out/'SOURCE_MANIFEST.json',sources);write(out/'RUN_SUMMARY.json',summary)
        os.environ['A054_PATCH_OUTPUT']=str(out)
        ledger=GateLedger(load_gate_plan(root/'gate_plan.json'))
        spec=importlib.util.spec_from_file_location('a054_diagnostic_pipeline',HERE/'pipeline_full.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        try:
            backend=mod.run_scientific_pipeline(root,{'isolated_output':str(out)},ledger,'FULL');write(out/'BACKEND_MANIFEST.json',backend)
            from a054_state.commitment import compute_implementation_bundle
            req(compute_implementation_bundle(root)[0]==actual,'Parent source commitment changed during execution')
            req(sha(root/'configs/full.json')==read(out/'PATCH_FREEZE.json')['full_config_sha256'],'FULL configuration changed during execution')
            req(sha(root/'admission/CROSS_CARRIER_MANIFEST.json')==read(out/'PATCH_FREEZE.json')['carrier_manifest_sha256'],'Carrier manifest changed during execution')
            summary['execution_status']='EVALUATORS_COMPLETED'
        except Exception as e:
            write(out/'RUN_ERROR.json',{'error':str(e),'traceback':traceback.format_exc()});summary['execution_status']='INCOMPLETE'
        for gid,definition in ledger.defs.items():
            if ledger.status(gid) is None: ledger.record(gid,'DEFERRED' if gid=='G9' else 'UNRESOLVED',execution_status='NOT_EXECUTED',reason='Reveal forbidden' if gid=='G9' else 'Evaluator did not complete')
        ledger.write(out/'GATE_LEDGER.json');write(out/'RUN_SUMMARY.json',summary)
        try: render_status=render(root,out,app,a.engine)
        except Exception as e: render_status={'status':'FAIL','error':str(e),'traceback':traceback.format_exc()}
        write(out/'REPORT_VERIFICATION.json',render_status)
        dest=archive(out);print('Evidence archive:',dest);print('Report:',out/'app07_report'/'report.pdf' if render_status['status']=='PASS' else 'NOT GENERATED');print(summary['execution_status'],render_status['status'])
    return 0 if summary['execution_status']=='EVALUATORS_COMPLETED' and render_status['status']=='PASS' else 2

if __name__=='__main__':
    try: raise SystemExit(main())
    except Exception as e: print('[STOP]',e,file=sys.stderr);raise SystemExit(2)
