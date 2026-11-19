"""A077 EM Leapfrogging v0.1.1. Source-locked external Euler bridge + output archiver.

NOT an Euler helix initial-condition adapter: frozen generator's provider a077 is
an older ring benchmark. Never compare its numerical outputs as helix parity.
Framework technical preflight does not perform FREEZE/CERTIFY.
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, platform, re, shutil, subprocess, sys, time, traceback, zipfile
from pathlib import Path

HERE=Path(__file__).resolve().parents[1]
VERSION=HERE.name
EXPECTED_VERSION='A077_EM_Leapfrogging_v0.1.1'
GENERATOR='EulerTrajectoryResolutionGenerator_v0.4.0'
MAX_DISCOVERY_DEPTH=8

def filehash(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()

def jd(path,obj):
    Path(path).write_text(json.dumps(obj,indent=2,ensure_ascii=False,default=str,allow_nan=False)+'\n',encoding='utf-8')

def locate_dir(root,name):
    root=Path(root)
    if not root.is_dir():return None
    if root.name.lower()==name.lower():return root.resolve()
    for current,dirs,_ in os.walk(root):
        rel=len(Path(current).relative_to(root).parts)
        if rel>=MAX_DISCOVERY_DEPTH:
            dirs[:]=[]
            continue
        dirs[:]=[d for d in dirs if d not in {'.git','node_modules','__pycache__','.venv','venv','outputs'} and not d.endswith('_outputs')]
        for d in dirs:
            if d.lower()==name.lower():return (Path(current)/d).resolve()
    return None

def workbench_root(args):
    explicit=args.workbench_root or os.getenv('SST_WORKBENCH_ROOT')
    if explicit:return Path(explicit).resolve()
    for p in (HERE,*HERE.parents):
        if p.name.lower()=='sst-workbench':return p
    return None

def resolve_paths(args):
    root=workbench_root(args)
    genarg=args.generator_root or os.getenv('SST_EULER_GENERATOR_ROOT')
    srcarg=args.euler_source or os.getenv('SST_EULER_A077_SOURCE')
    generator=Path(genarg).resolve() if genarg else (locate_dir(root,GENERATOR) if root else None)
    if srcarg: source=Path(srcarg).resolve()
    elif root:
        parent=root/'01_research'/'A_falsifiers'/'A077_Electron_Layer_Leapfrogging'
        source=next((parent/n for n in ['A077-v0.1.0','A077-v0.1.1','A077-v0.1.2'] if (parent/n/'science'/'euler_field.py').is_file()),None)
    else: source=None
    return root,generator,source

def run_process(argv,cwd,logbase,env=None):
    logbase.parent.mkdir(parents=True,exist_ok=True)
    started=time.monotonic()
    try:
        p=subprocess.run(list(map(str,argv)),cwd=str(cwd),env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,errors='replace')
        status={'executed':True,'returncode':p.returncode,'wall_seconds':round(time.monotonic()-started,3),'command':list(map(str,argv))}
        logbase.with_suffix('.stdout.txt').write_text(p.stdout,encoding='utf-8')
        logbase.with_suffix('.stderr.txt').write_text(p.stderr,encoding='utf-8')
        return status,p.stdout
    except Exception as exc:
        logbase.with_suffix('.stderr.txt').write_text(f'{type(exc).__name__}: {exc}\n',encoding='utf-8')
        return {'executed':False,'status':'BLOCKED','error':f'{type(exc).__name__}: {exc}','command':list(map(str,argv))},''

def last_json(text):
    for i in range(len(text)):
        if text[i]=='{':
            try:
                o=json.loads(text[i:])
                if isinstance(o,dict):return o
            except (ValueError,TypeError):pass
    return None

def technical_preflight(generator,source,run_dir,python=sys.executable):
    report={'generator':{'status':'BLOCKED_NOT_FOUND'},'framework':{'status':'BLOCKED_NOT_RUN'},'source':{'status':'BLOCKED_NOT_RUN'}}
    if not generator or not (generator/'resolver'/'gpu_run.py').is_file():return report
    report['generator']={'status':'FOUND_UNVERIFIED','path':str(generator)}
    version_source=(generator/'resolver'/'gpu_run.py').read_text(encoding='utf-8',errors='replace')
    match=re.search(r"(?m)^VERSION\s*=\s*['\"]([^'\"]+)['\"]",version_source)
    found=match.group(1) if match else None
    report['generator'].update({'reported_version':found,'expected_version':'v0.4.0'})
    if found!='v0.4.0':
        report['generator']['status']='BLOCKED_VERSION_MISMATCH';return report
    report['generator']['status']='PINNED_VERSION_FOUND'
    fp=generator/'framework_preflight.py'
    if fp.is_file():
        info,txt=run_process([python,str(fp)],generator,run_dir/'logs'/'framework_preflight')
        parsed=last_json(txt)
        okay=bool(info.get('returncode')==0 and parsed and parsed.get('runtime')=='1.1.2' and parsed.get('source_files_verified')==163)
        report['framework']={'status':'PASS_TECHNICAL_PREFLIGHT' if okay else 'BLOCKED_PREFLIGHT',**info,'receipt':parsed,'official_certification':'NOT_EXECUTED'}
    else:
        report['framework']={'status':'BLOCKED_PREFLIGHT_SCRIPT_MISSING'}
    if not source or not source.is_dir():
        report['source']={'status':'BLOCKED_PINNED_SOURCE_NOT_FOUND'}
    else:
        checker='import json,sys;from resolver.adapters import check_source;print(json.dumps(check_source("a077",__import__("pathlib").Path(sys.argv[1]))))'
        info,txt=run_process([python,'-c',checker,str(source)],generator,run_dir/'logs'/'euler_source_pin')
        parsed=last_json(txt)
        okay=bool(info.get('returncode')==0 and parsed and set(parsed)=={'science/euler_field.py','configs/euler_pilot.json'})
        report['source']={'status':'PASS_SOURCE_PIN' if okay else 'BLOCKED_SOURCE_PIN',**info,'source_root':str(source),'sha256':parsed}
    return report

def run_euler_mode(mode,args,generator,source,run_dir,preflight):
    if preflight['generator']['status']!='PINNED_VERSION_FOUND' or preflight['framework']['status']!='PASS_TECHNICAL_PREFLIGHT' or preflight['source']['status']!='PASS_SOURCE_PIN':
        return {'status':'BLOCKED_PREFLIGHT','executed':False,'mode':mode}
    # Critical: provider a077 is the frozen 2026-10 electron-layer RING source,
    # NOT this new two-periodic-HELIX candidate. Comparability is control only.
    if mode=='cpu':
        cmd=[sys.executable,'-m','resolver.run','--provider','a077','--source',str(source),'--case',args.case,'--grid',str(args.grid),'--time',str(args.time),'--dt',str(args.dt),'--markers',str(args.markers),'--trials','1','--output-parent',str(run_dir/'external_euler'/'cpu')]
    else:
        cmd=[sys.executable,'-m','resolver.gpu_run','--provider','a077','--source',str(source),'--case',args.case,'--grid',str(args.grid),'--time',str(args.time),'--dt',str(args.dt),'--markers',str(args.markers),'--trials','1','--precision','dd32-tracer','--device','xpu','--output-parent',str(run_dir/'external_euler'/'xpu'),'--execute']
    info,txt=run_process(cmd,generator,run_dir/'logs'/f'external_{mode}')
    receipt={'mode':mode,'result_scope':'FROZEN_A077_RING_CONTROL_NOT_TWO_HELICES','framework_certify':'NOT_EXECUTED',**info}
    if info.get('returncode')!=0:receipt['status']='FAIL_EXTERNAL_EXECUTION';return receipt
    base=run_dir/'external_euler'/mode
    manifests=list(base.rglob('RUN_MANIFEST.json'))
    if len(manifests)!=1:
        receipt['status']='BLOCKED_MANIFEST_MISSING_OR_AMBIGUOUS';return receipt
    manifest=json.loads(manifests[0].read_text(encoding='utf-8'))
    receipt['manifest_path']=str(manifests[0].relative_to(run_dir))
    receipt['manifest_sha256']=filehash(manifests[0]);receipt['euler_status']=manifest.get('status',manifest.get('physics_status'))
    if mode=='xpu':
        proofs=list(manifests[0].parent.glob('GPU_BACKEND_EVIDENCE.json'))
        if not proofs:receipt['status']='BLOCKED_GPU_EVIDENCE_MISSING';return receipt
        proof=json.loads(proofs[0].read_text(encoding='utf-8'))
        if proof.get('actual_backend')!='torch_xpu' or proof.get('executed') is not True or manifest.get('actual_xpu_run') is not True:
            receipt['status']='BLOCKED_NOT_TRUE_GPU';return receipt
        receipt['status']='EXECUTED_GPU_FP32_SCREENING_ONLY'
    else:
        receipt['status']='EXECUTED_CPU_EULER_CONTROL_NOT_CERTIFIED'
    return receipt

def bundle_run(folder,outputbase):
    # Only run files, never self-hash the output manifests or the ZIP itself.
    files={str(p.relative_to(folder)).replace('\\','/'):filehash(p) for p in sorted(folder.rglob('*')) if p.is_file() and p.name!='OUTPUT_MANIFEST.json'}
    jd(folder/'OUTPUT_MANIFEST.json',{'schema':'SST-OUTPUT-HASHES-1','files':files,'hash_scope':'all regular run files excluding OUTPUT_MANIFEST.json itself'})
    dest=outputbase/(folder.name+'_outputs.zip')
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(folder.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(folder))
    h=filehash(dest)
    (Path(str(dest)+'.sha256')).write_text(f'{h}  {dest.name}\n',encoding='ascii')
    # Verify archive CRC now, fail closed.
    with zipfile.ZipFile(dest) as z:
        bad=z.testzip()
        if bad:raise ValueError('ZIP_CRC_FAILED '+bad)
    return dest,h

def main(argv=None):
    ap=argparse.ArgumentParser(description='A077 EM v0.1.1 external-framework bridge and sibling output packaging')
    ap.add_argument('--workbench-root');ap.add_argument('--generator-root');ap.add_argument('--euler-source')
    ap.add_argument('--out-base',help='Overrides A077_OUTPUT_BASE; defaults to sibling A077_EM_Leapfrogging_v0.1.1_outputs')
    ap.add_argument('--euler',choices=['none','cpu','xpu','both'],default='none',help='Heavy frozen A077 ring Euler control, not helical Euler; opt in explicitly')
    ap.add_argument('--case',choices=['no_toroidal','toroidal_plus','toroidal_minus'],default='toroidal_plus')
    ap.add_argument('--grid',type=int,default=48);ap.add_argument('--time',type=float,default=.02);ap.add_argument('--dt',type=float,default=.002);ap.add_argument('--markers',type=int,default=16)
    ap.add_argument('--skip-tests',action='store_true');ap.add_argument('--no-plot',action='store_true')
    ap.add_argument('--preflight-only',action='store_true');ap.add_argument('--strict-external',action='store_true',help='Return nonzero unless Framework and source preflights are verified')
    args=ap.parse_args(argv)
    if HERE.name!=EXPECTED_VERSION:ap.error('Expected version folder '+EXPECTED_VERSION)
    if args.grid<16 or args.grid%2 or args.time<=0 or args.dt<=0 or args.markers<1:ap.error('invalid external Euler parameters')
    outputbase=Path(args.out_base or os.getenv('A077_OUTPUT_BASE') or HERE.parent/(VERSION+'_outputs')).resolve()
    if outputbase==HERE or HERE in outputbase.parents:ap.error('Refusing outputs inside version source directory')
    outputbase.mkdir(parents=True,exist_ok=True)
    tag=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run=outputbase/(VERSION+'_'+tag)
    run.mkdir(exist_ok=False)
    result={'schema':'SST-A077-EM-PIPELINE-1','version':VERSION,'run_id':run.name,
       'status':'DEVELOPMENT_NOT_CERTIFIED','execution_start_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
       'workdir':str(HERE),'output_directory':str(run),'python':platform.python_version(),
       'mode':args.euler,'scientific_claims':{'two_helix_euler':'NOT_IMPLEMENTED','local_em_full_maxwell':'FAIL_AS_GENERAL_MAXWELL_MAPPING','general_sst_em':'UNRESOLVED'},
       'external_euler_scope':'FROZEN_A077_RING_CONTROL_NOT_HELICAL_EULER','framework_freeze_certify':'NOT_EXECUTED',
       'seed_name':'two dimensionless periodic helices for filament; external A077 control uses original source-pinned rings'}
    status_code=0
    try:
        if not args.preflight_only:
            if not args.skip_tests:
                receipt,_=run_process([sys.executable,'-m','unittest','discover','-s','tests','-v'],HERE,run/'logs'/'unit_tests')
                result['unit_tests']={'status':'PASS' if receipt.get('returncode')==0 else 'FAIL',**receipt}
                if receipt.get('returncode')!=0:raise RuntimeError('TESTS_FAILED')
            out=run/'filament';out.mkdir()
            receipt,_=run_process([sys.executable,str(HERE/'src'/'emlf.py'),'--config',str(HERE/'config.json'),'--out',str(out)],HERE,run/'logs'/'filament')
            result['filament']={'status':'EXECUTED_EXPLORATORY' if receipt.get('returncode')==0 else 'FAIL',**receipt}
            if receipt.get('returncode')!=0:raise RuntimeError('FILAMENT_FAILED')
            if not args.no_plot:
                plot,_=run_process([sys.executable,str(HERE/'src'/'plot_results.py'),'--out',str(out)],HERE,run/'logs'/'plot')
                result['plot']={'status':'PASS' if plot.get('returncode')==0 else 'OPTIONAL_NOT_AVAILABLE',**plot}
        root,generator,source=resolve_paths(args)
        result['dependency_paths']={'workbench':str(root) if root else None,'generator':str(generator) if generator else None,'pinned_legacy_a077_source':str(source) if source else None}
        preflight=technical_preflight(generator,source,run)
        jd(run/'TECHNICAL_PREFLIGHT.json',preflight)
        result['technical_preflight']={k:v.get('status') for k,v in preflight.items()}
        if args.strict_external and (preflight['framework']['status']!='PASS_TECHNICAL_PREFLIGHT' or preflight['source']['status']!='PASS_SOURCE_PIN'):
            status_code=2
        result['external_runs']={}
        for mode in (['cpu','xpu'] if args.euler=='both' else [args.euler] if args.euler!='none' else []):
            result['external_runs'][mode]=run_euler_mode(mode,args,generator,source,run,preflight)
            if result['external_runs'][mode]['status'].startswith(('BLOCKED','FAIL')):status_code=2
        result['validation_lanes']={
            'reference':{'filament':result.get('filament',{}).get('status','NOT_RUN'),'euler_ring_control':result['external_runs'].get('cpu',{}).get('status','NOT_RUN'), 'helical_euler':'NOT_RUN','scientific_certification':'NOT_CERTIFIED'},
            'accelerator':{'euler_ring_control':result['external_runs'].get('xpu',{}).get('status','NOT_RUN'),'helical_euler':'NOT_RUN','scientific_certification':'NOT_CERTIFIED'},
            'official_framework':{'technical_preflight':preflight['framework']['status'],'FREEZE':'NOT_EXECUTED','CERTIFY':'NOT_EXECUTED'}}
        prior=HERE/'PREVIOUS_V010_OUTPUTS.zip'
        result['prior_results']={'file':prior.name,'sha256':filehash(prior)} if prior.exists() else {'status':'NOT_AVAILABLE'}
        jd(run/'GATE_LEDGER.json',{'status':'DEVELOPMENT_NOT_CERTIFIED','gates':[
            {'id':'G00','status':'PASS' if result.get('unit_tests',{}).get('status')=='PASS' else 'UNRESOLVED','scope':'UNIT_SMOKE_ONLY'},
            {'id':'G01','status':'PASS' if result.get('filament',{}).get('status')=='EXECUTED_EXPLORATORY' else 'UNRESOLVED','scope':'FILAMENT_EXPLORATORY_ONLY'},
            {'id':'G02','status':'UNRESOLVED','reason':'No full recurring leapfrogging cycle or spatial convergence certified'},
            {'id':'G03','status':'UNRESOLVED','reason':'No closed finite-core helical Euler parity'},
            {'id':'G04','status':preflight['framework']['status'],'scope':'TECHNICAL_INTEGRATION_ONLY'},
            {'id':'G05','status':'FAIL','reason':'Local EM mapping cannot provide general Maxwell system'},
            {'id':'G06','status':'UNRESOLVED','reason':'No independent EM charge and wave derivation'},
            {'id':'G07','status':'BLOCKED','reason':'Ruban Trefoil Euler seed not connected'}]})
    except Exception as exc:
        status_code=2
        result['fatal_error']=f'{type(exc).__name__}: {exc}'
        (run/'ERROR_TRACE.txt').write_text(traceback.format_exc(),encoding='utf-8')
    finally:
        result['execution_end_utc']=dt.datetime.now(dt.timezone.utc).isoformat()
        result['exit_status']=status_code
        jd(run/'RUN_MANIFEST.json',result)
        jd(run/'HEARTBEAT.json',{'timestamp_utc':result['execution_end_utc'],'completed':True,'exit_status':status_code})
        bundle,h=bundle_run(run,outputbase)
        print(json.dumps({'result_status':result['status'],'exit_code':status_code,'run_dir':str(run),'archive':str(bundle),'sha256':h,'technical_preflight':result.get('technical_preflight'),'validation_lanes':result.get('validation_lanes')},indent=2))
    return status_code

if __name__=='__main__':raise SystemExit(main())
