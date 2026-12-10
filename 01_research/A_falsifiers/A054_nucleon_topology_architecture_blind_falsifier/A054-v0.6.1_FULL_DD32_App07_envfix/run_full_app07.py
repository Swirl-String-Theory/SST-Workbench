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

def preflight(root,wb,framework):
    sys.path.insert(0,str(root))
    from a054_state.migration import verify_protocol
    from a054_state.admission import validate_manifest
    from a054_state.commitment import compute_implementation_bundle,expected_commitment
    req(sha(root/'experiment/pipeline.py')==(HERE/'PARENT_PIPELINE_SHA256.txt').read_text().strip(),'Parent pipeline bytes differ from patch base')
    # Parent v1.0.10 pins remain historical integrity constraints, never imported.
    pin=read(root/'FRAMEWORK_SOURCE_PIN.json'); old=wb/pin['selected_source']
    req(len(pin['verification'])==112,'Parent framework pin incomplete')
    for row in pin['verification']: req(sha(old/row['path'])==row['sha256'],'Parent framework integrity mismatch: '+row['path'])
    proto=verify_protocol(root)
    fw=verify_framework(framework)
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

def verify_framework(framework):
    fw=Path(framework).resolve(); manifest=fw/'PACKAGE_MANIFEST.json'
    req(sha(manifest)==(HERE/'FRAMEWORK_RC2_MANIFEST_SHA256.txt').read_text().strip(),'Wrong framework release bytes; require v1.1.2 RC2 GPU_AUTOENV')
    rows=read(manifest)['files']; req(len(rows)==163,'Framework manifest incomplete')
    for r in rows:
        p=(fw/r['path']).resolve();req(p.is_relative_to(fw) and p.is_file() and p.stat().st_size==r['size'] and sha(p)==r['sha256'],'Framework source mismatch: '+r['path'])
    req(not any(k=='sst_falsifier' or k.startswith('sst_falsifier.') for k in sys.modules),'Framework already imported')
    sys.path.insert(0,str(fw)); import sst_falsifier
    req(sst_falsifier.__version__=='1.1.2' and Path(sst_falsifier.__file__).resolve().is_relative_to(fw),'Framework import mismatch')
    return fw

def find_framework(wb,explicit):
    if explicit:return Path(explicit).resolve()
    name='SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV'
    hits=[p for p in (wb/'06_templates').rglob(name) if (p/'PACKAGE_MANIFEST.json').is_file()]
    if not hits: hits=[p for p in wb.rglob(name) if (p/'PACKAGE_MANIFEST.json').is_file()]
    req(len(hits)==1,'Expected one v1.1.2 RC2; supply --framework PATH')
    return hits[0]

def gate_rows(raw):
    rows=raw.get('records',[])
    if isinstance(rows,dict): return [dict(v,gate_id=k) for k,v in rows.items()]
    return rows

def report_contract(root,out):
    science=read(root/'science_contract.json'); cfg=read(root/'configs/full.json'); plan=read(root/'gate_plan.json')
    raw=read(out/'GATE_LEDGER.json') if (out/'GATE_LEDGER.json').exists() else {'records':[]}
    ledger={r.get('gate_id',r.get('id')):r for r in gate_rows(raw)}
    evidence=[]
    for name in ['PATCH_FREEZE.json','SOURCE_MANIFEST.json','GATE_LEDGER.json','A054_IMPLEMENTATION_VERIFICATION.json','E013_CAMPAIGN_BINDING.json','A054_SOURCE_ADMISSION.json','NATIVE_PARITY.json','A054_STATE_SELECTION_RESULTS.jsonl','A054_PROVIDER_CONVERGENCE.json','A054_CLASSIFICATION.json','BACKEND_MANIFEST.json','RUN_ERROR.json','RUN_SUMMARY.json','DEPENDENCY_CAVEATS.json','DD32_SCREENING.json','DD32_STATE_SELECTION_RESULTS.jsonl','DD32_BUILD.json','DD32_BUILD.log','DD32_WORKER.log']:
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
        if gid=='G6' and 'DD32_SCREENING.json' in eids: refs.append('DD32_SCREENING.json')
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
    for gid,backend in [('G5','C++/pybind11 FP64'),('G6','Intel Arc A770 SYCL/DD32 screening only')]:
        g=next(x for x in gates if x['id']==gid); st=g['status']; runs.append({'id':gid+'-backend','backend':backend,'status':st if st in ('PASS','FAIL','BLOCKED','NOT_EXECUTED','UNRESOLVED') else 'UNKNOWN','evidence_refs':g['evidence_refs'],'note':g['justification']})
    gpu=read(out/'DD32_SCREENING.json') if (out/'DD32_SCREENING.json').is_file() else {}
    for r in gpu.get('rows',[]):
        rid=str(r['static_seed_id']); metrics={k:r[k] for k in ['initial_energy','final_energy','final_stationarity','stationary','ringdown_bounded','hessian_fd_converged','source_energy_relative_l2','endpoint_energy_relative_l2','common_state_gradient_scaled_error','common_state_hessian_scaled_error','gpu_pair_calls','elapsed_s'] if k in r}
        runs.append({'id':'DD32-'+rid,'backend':'Intel Arc A770 SYCL DD32 energy / host selector','status':'COMPLETED_EXPLORATORY' if r.get('completed') and r.get('optimizer_numerically_resolved') else 'UNRESOLVED','metrics':metrics,'evidence_refs':['DD32_SCREENING.json'],'note':str(r.get('error','Screening only; no CPU fallback'))})
        for key,label in [('energy','DD32 constrained energy'),('stationarity','DD32 stationarity')]:
            h=[(q.get('iteration'),q.get(key)) for q in r.get('history',[]) if isinstance(q.get('iteration'),(int,float)) and isinstance(q.get(key),(int,float)) and math.isfinite(q[key])]
            if len(h)>=2:series.append({'name':label+' / '+rid,'x':[q[0] for q in h],'y':[q[1] for q in h],'x_label':'Selector iteration','y_label':label+' (dimensionless)','source_evidence':'DD32_SCREENING.json'})
    summary=read(out/'RUN_SUMMARY.json'); status='UNRESOLVED' if rows else 'BLOCKED'
    return clean({'contract_version':'1.0.0','report_id':out.name,'family':{'catalog_id':'A054','version':'v0.6.1 DD32 diagnostic patch','title':'A054 — FULL state-selection diagnostic','plugin':'generic','source_path':str(root)},'framework':{'name':'SST Falsifier Framework','version':'1.1.2 RC2 GPU_AUTOENV','verification_status':summary.get('preflight_status','NOT VERIFIED'),'reporter_role':'RENDER_ONLY_NO_SCIENCE_PROMOTION','manifest_sha256':(HERE/'FRAMEWORK_RC2_MANIFEST_SHA256.txt').read_text().strip()},'research':{'question':science['research_question'],'hypothesis':science['null_hypothesis']+' / '+science['alternative_hypothesis'],'falsification_criterion':' '.join(x['criterion'] for x in science['falsification_criteria']),'scope':'FULL numerical profile on the five pinned admission carriers only. No mass reveal, registry promotion or A057 handoff.'},'methods':[{'name':e['id']+' '+e['purpose'],'description':e['dimensional_check'],'equations':[{'latex':e['latex'],'status':'DEFINED','caption':e['purpose']}]} for e in science['equations']],'evidence':evidence,'runs':runs,'gates':gates,'conclusion':{'scientific_status':status,'observed':f'{len(rows)} CPU carrier results; {gpu.get("completed_carriers",0)} DD32 carrier results. GPU screening: {gpu.get("status","NOT_EXECUTED")}. Execution: '+summary['execution_status'],'unresolved':'One provider per admitted topology; FULL confirmation topology 6_2 absent; DD32 screening is not certification. Gate verdicts are diagnostic.','next_experiment':'Qualify independently sourced E011/E013 provider coverage under a separate preregistration.','limitations':['Reduced dimensionless Hamiltonian and ringdown, not full Euler dynamics.','Historical source pins retained; separate diagnostic patch freeze, not framework science FREEZE.','DD32 uses two binary32 components; device kernels compute line energy and reduction; geometry projection, finite differences and optimization remain on the host.','Framework v1.1.2 RC2 same-byte Windows hardware acceptance is not established by this patch.']},'references':[{'key':'A054','citation':'O. Iskandarani (2026), A054-v0.6.0 science contract and gate plan.'}],'series':series,'raw_source':{'gate_ledger':raw,'run_summary':summary,'full_config':cfg,'carrier_rows':rows,'dd32_screening':gpu,'native_parity':read(out/'NATIVE_PARITY.json') if (out/'NATIVE_PARITY.json').exists() else None,'provider_convergence':read(out/'A054_PROVIDER_CONVERGENCE.json') if (out/'A054_PROVIDER_CONVERGENCE.json').exists() else None},'report_options':{'include_contract_appendix':True,'language':'en'}})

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
    p=argparse.ArgumentParser();p.add_argument('--workbench',type=Path,default=DEFAULT_WB);p.add_argument('--instance');p.add_argument('--framework',type=Path);p.add_argument('--app07',type=Path);p.add_argument('--engine',choices=['pdflatex','lualatex'],default='pdflatex');p.add_argument('--preflight-only',action='store_true');a=p.parse_args()
    wb=a.workbench.resolve(); root=locate(wb,a.instance);app=(a.app07 or wb/APP_REL).resolve()
    check_patch(); req((app/'app07/schemas/report_contract_v1.schema.json').is_file(),'app07 v0.2.1 missing; use --app07 PATH')
    req(sha(app/'app07/schemas/report_contract_v1.schema.json')==(HERE/'APP07_SCHEMA_SHA256.txt').read_text().strip(),'app07 schema changed')
    for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']: os.environ[k]='1'
    fw,proto,actual,admitted,sources=preflight(root,wb,find_framework(wb,a.framework))
    if a.preflight_only: print('PASS: parent source pins, five carriers, framework and app07 schema. No science executed.');return 0
    from sst_falsifier.gates import GateLedger,load_gate_plan
    from sst_falsifier.output_policy import instance_lock
    import numpy as np
    rid='A054_v0.6.1_FULL_DD32_'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8]
    out=root.parent/'diagnostic_v0.6.1_dd32_app07'/rid;out.mkdir(parents=True,exist_ok=False)
    summary={'run_id':rid,'profile':'FULL','scope':'five pinned admission carriers','preflight_status':'Parent source pins and v1.1.2 RC2 bytes verified; separate v0.6.1 diagnostic freeze; hardware qualification not implied','execution_status':'STARTED','scientific_status_promoted':False,'pilot_validated':False,'full_campaign_released':False,'reveal_allowed':False,'a057_handoff_allowed':False,'gpu_executed':False,'gpu_status':'NOT_EXECUTED'}
    with instance_lock(root):
        write(out/'PATCH_FREEZE.json',{'patch_manifest_sha256':sha(HERE/'PATCH_MANIFEST.json'),'framework_version':'1.1.2 RC2 GPU_AUTOENV','framework_manifest_sha256':sha(fw/'PACKAGE_MANIFEST.json'),'parent_migration_protocol_sha256':proto['bundle_sha256'],'parent_implementation_sha256':actual,'full_config_sha256':sha(root/'configs/full.json'),'carrier_manifest_sha256':sha(root/'admission/CROSS_CARRIER_MANIFEST.json'),'app07_schema_sha256':sha(app/'app07/schemas/report_contract_v1.schema.json'),'provider_counts':admitted['provider_counts'],'python':sys.version,'platform':platform.platform(),'numpy':np.__version__})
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
            summary['gpu_executed']=read(out/'DD32_SCREENING.json').get('executed',False) if (out/'DD32_SCREENING.json').is_file() else False
            summary['gpu_status']=ledger.status('G6')
            check_patch()
            req(sha(fw/'PACKAGE_MANIFEST.json')==read(out/'PATCH_FREEZE.json')['framework_manifest_sha256'],'Framework manifest changed during execution')
            for row in read(fw/'PACKAGE_MANIFEST.json')['files']:req(sha(fw/row['path'])==row['sha256'],'Framework file changed during execution: '+row['path'])
            for name,module in list(sys.modules.items()):
                if name=='sst_falsifier' or name.startswith('sst_falsifier.'):
                    req(getattr(module,'__file__',None) and Path(module.__file__).resolve().is_relative_to(fw),'Mixed framework import: '+name)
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
    return 0 if summary['execution_status']=='EVALUATORS_COMPLETED' and render_status['status']=='PASS' and summary.get('gpu_status')=='PASS' else 2

if __name__=='__main__':
    try: raise SystemExit(main())
    except Exception as e: print('[STOP]',e,file=sys.stderr);raise SystemExit(2)
