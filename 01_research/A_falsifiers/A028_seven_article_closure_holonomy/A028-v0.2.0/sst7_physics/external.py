"""Exact provider integration: unchanged Euler Trajectory Generator 0.4.0 + Framework 1.1.2.

No emulator of official Euler sources, no automatic CPU fallback for GPU.
"""
from __future__ import annotations
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
from .seeds import seed_report

SOURCE_PINS={
'a075': {'experiment/euler3d.py':'e66cb8430d70e2738f6ddb2505d446c47b2a11cb71d9f6310ebbb2321748a063',
         'experiment/ruban.py':'6c402e8f9928556f3593447ef85f7874d23f472f21d689261a30bafa623642f6'},
'a077': {'science/euler_field.py':'04e45be7a79da52a018c04cf2e8144efa98e27c4931ed123af20832bd9b4f90d',
         'configs/euler_pilot.json':'38b08c59eed3e33fcd48d3d3869fcb39de7cd26ba72fe65f0860c1df63044e99'}}

def sha256(path:Path):
    h=hashlib.sha256();
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def locate(env:str,wb:Path,required_rel:str,validator=None):
    if os.environ.get(env):return Path(os.environ[env]).expanduser().resolve()
    # Bounded local repository search; do not alter the user's tree.
    if not wb.is_dir():return None
    exclude={'.venv','venv','node_modules','.git','__pycache__','.pytest_cache','outputs','archive'}
    for root,dirs,files in os.walk(wb):
        rp=Path(root)
        dirs[:]=[d for d in dirs if d not in exclude and not d.lower().endswith(('-outputs','_outputs')) and len(rp.relative_to(wb).parts)<7]
        if (rp/required_rel).is_file() and (validator is None or validator(rp)):
            return rp
    return None

def preflight(need_a077=True):
    wb=Path(os.environ.get('SST_WORKBENCH_ROOT',r'C:\workspace\projects\SST-Workbench'))
    def match_etg(p):
        f=p/'resolver/gpu_run.py'
        if not f.is_file():return False
        t=f.read_text(encoding='utf8',errors='replace')
        return "VERSION='v0.4.0'" in t or 'VERSION="v0.4.0"' in t
    def match_pin(prov):
        return lambda root: all((root/rel).is_file() and sha256(root/rel)==h
                                for rel,h in SOURCE_PINS[prov].items())
    etg=locate('SST7_ETG_ROOT',wb,'framework_bootstrap.py',match_etg)
    a075=locate('SST7_A075_ROOT',wb,'experiment/euler3d.py',match_pin('a075'))
    a077=locate('SST7_A077_ROOT',wb,'science/euler_field.py',match_pin('a077'))
    data={'requested':{'euler':'0.4.0','framework':'1.1.2','ruban_b0':seed_report(32)['b0_exact'],
                       'required_gpu':'intel_xpu_actual_kernels'},'roots':{'euler':str(etg) if etg else None,
                       'a075':str(a075) if a075 else None,'a077':str(a077) if a077 else None},
          'pin_matches':{},'requirements':{},'framework_source_attestation':None,'status':'BLOCKED'}
    if etg:
        version_file=etg/'resolver/gpu_run.py'
        text=version_file.read_text(encoding='utf8',errors='replace') if version_file.is_file() else ''
        data['requirements']['EulerGenerator_v0.4.0_source']='VERSION=\'v0.4.0\'' in text or 'VERSION="v0.4.0"' in text
        runtime=etg/'_sst_runtime'
        freeze=runtime/'FRAMEWORK_CANONICAL_FREEZE.json'
        # 0.4.0 normally stores attestation at project root; also check sibling freeze.
        if not freeze.is_file():freeze=etg/'FRAMEWORK_CANONICAL_FREEZE.json'
        if freeze.is_file():
            try:
                record=json.loads(freeze.read_text(encoding='utf-8'))
                data['framework_source_attestation']={'file':str(freeze),'hash':sha256(freeze),
                    'version':record.get('version'),'status':record.get('status'),
                    'verified_files':record.get('source_files_verified')}
                data['requirements']['Framework_v1.1.2_freeze_manifest']=record.get('version')=='1.1.2' and record.get('status')=='CANONICAL_FROZEN' and record.get('source_files_verified')==163
            except (ValueError, OSError) as e:data['requirements']['Framework_v1.1.2_freeze_manifest']=False
        else:data['requirements']['Framework_v1.1.2_freeze_manifest']=False
        data['requirements']['Framework_bootstrap_present']=(etg/'framework_bootstrap.py').is_file()
    else:
        data['requirements'].update({'EulerGenerator_v0.4.0_source':False,'Framework_v1.1.2_freeze_manifest':False,'Framework_bootstrap_present':False})
    for prov,root in [('a075',a075),('a077',a077)]:
        data['pin_matches'][prov]={}
        for rel,expected in SOURCE_PINS[prov].items():
            p=(root/rel) if root else None
            real=sha256(p) if p and p.is_file() else None
            data['pin_matches'][prov][rel]={'matches':real==expected,'expected_sha256':expected,'actual_sha256':real}
        data['requirements'][prov+'_pinned']=all(v['matches'] for v in data['pin_matches'][prov].values())
    data['requirements']['A075_Ruban_source_seed_present']=bool(a075 and (a075/'inputs/ruban_t23').is_dir())
    required=['EulerGenerator_v0.4.0_source','Framework_v1.1.2_freeze_manifest','Framework_bootstrap_present',
              'a075_pinned','A075_Ruban_source_seed_present']+(['a077_pinned'] if need_a077 else [])
    data['status']='PREFLIGHT_PATHS_HASHES_OK_NOT_RUNTIME_CERTIFIED' if all(data['requirements'].get(z) for z in required) else 'BLOCKED_MISSING_OR_UNPINNED_SOURCE'
    # Framework bootstrap does runtime 163-file hash verification before each official GPU run.
    data['runtime_hash_check']='NOT_EXECUTED_BY_PREFLIGHT; GPU command calls framework_bootstrap.resolve_framework_root'
    return data

def run_one(pre,provider,backend,output_dir,grid=48,final_time=.02,dt=.002,markers=16,seed=77075,execute=False,core_factor=1.0,box_length=None):
    if backend not in ('python_fp64','intel_xpu_fp32'):
        raise ValueError('unsupported GPU backend: Euler 0.4.0 is XPU FP32, not a CUDA Euler solver')
    if pre['status']!='PREFLIGHT_PATHS_HASHES_OK_NOT_RUNTIME_CERTIFIED':
        raise RuntimeError('FAIL_CLOSED: cannot run unverified pinned Euler/Framework sources')
    e=Path(pre['roots']['euler']);source=Path(pre['roots'][provider]);out=Path(output_dir)
    out.mkdir(parents=True,exist_ok=True)
    if backend=='python_fp64':
        py=os.environ.get('SST7_CPU_PYTHON',sys.executable)
        cmd=[py,'-m','resolver.run','--provider',provider,'--source',str(source),'--grid',str(grid),
             '--time',str(final_time),'--dt',str(dt),'--markers',str(markers),'--seed',str(seed),
             '--trials','1','--output-parent',str(out)]
        if provider=='a075':cmd+=['--geometry','ruban']
        else:cmd+=['--case','toroidal_plus']
        cmd+=['--core-factor',str(core_factor)]
        if box_length is not None:cmd+=['--box-length',str(box_length)]
    else:
        py=os.environ.get('SST7_GPU_PYTHON',sys.executable)
        cmd=[py,'-m','resolver.gpu_run','--provider',provider,'--source',str(source),'--grid',str(grid),
             '--time',str(final_time),'--dt',str(dt),'--markers',str(markers),'--seed',str(seed),
             '--trials','1','--precision','fp32','--device','xpu','--output-parent',str(out)]
        if provider=='a075':cmd+=['--geometry','ruban']
        else:cmd+=['--case','toroidal_plus']
        cmd+=['--core-factor',str(core_factor)]
        if box_length is not None:cmd+=['--box-length',str(box_length)]
        if execute:cmd+=['--execute']
    result={'backend':backend,'provider':provider,'command':cmd,'cwd':str(e),
            'scientific_execution':False,'state':'PLAN_ONLY' if not execute else 'STARTED',
            'matched_time':final_time,'matched_grid':grid,'declaration':'A077 is not automatically a leapfrog certification'}
    if execute:
        with (out/f'{provider}_{backend}.stdout.log').open('w',encoding='utf-8') as log:
            proc=subprocess.run(cmd,cwd=e,stdout=log,stderr=subprocess.STDOUT,check=False)
        result['returncode']=proc.returncode
        result['state']='EXECUTED' if proc.returncode==0 else 'FAILED'
        result['scientific_execution']=proc.returncode==0
        trace=latest_trajectory(out)
        result['trajectory_present']=trace is not None
        if proc.returncode==0 and trace is None:
            result['state']='FAILED_NO_TRAJECTORY'
            result['scientific_execution']=False
        if backend=='intel_xpu_fp32':
            evidences=list(out.rglob('GPU_BACKEND_EVIDENCE.json'))
            manifests=list(out.rglob('RUN_MANIFEST.json'))
            try:
                ev=json.loads(evidences[-1].read_text()) if evidences else {}
                mf=json.loads(manifests[-1].read_text()) if manifests else {}
                verified=bool(ev.get('executed') and ev.get('actual_backend')=='torch_xpu' and mf.get('actual_xpu_run'))
            except (ValueError, OSError):verified=False
            result['gpu_evidence_verified']=verified
            if result['state']=='EXECUTED' and not verified:
                result['state']='FAILED_GPU_EVIDENCE';result['scientific_execution']=False
        if not result['scientific_execution']:result['failure_log']=str(out/f'{provider}_{backend}.stdout.log')
    return result

def latest_trajectory(run_root:Path):
    matches=[]
    for p in Path(run_root).rglob('trajectory.npz'):
        if 'trial_0000' in p.parts:matches.append(p)
    return max(matches,key=lambda x:x.stat().st_mtime) if matches else None

def compare_euler_outputs(cpu_root,gpu_root):
    import numpy as np
    c=latest_trajectory(Path(cpu_root));g=latest_trajectory(Path(gpu_root))
    if not c or not g:return {'status':'NOT_EVALUABLE','reason':'matching real trajectory.npz missing'}
    with np.load(c,allow_pickle=False) as a,np.load(g,allow_pickle=False) as b:
        tc=np.asarray(a['times_solver']);tg=np.asarray(b['times_solver'])
        pc=np.asarray(a['positions_unwrapped_solver']);pg=np.asarray(b['positions_unwrapped_solver'])
        initc=np.asarray(a['initial_seed_positions_solver']);initg=np.asarray(b['initial_seed_positions_solver'])
    if tc.shape!=tg.shape or pc.shape!=pg.shape:return {'status':'FAIL','reason':'different time grid/trajectory shape'}
    if not np.allclose(tc,tg,rtol=0,atol=1e-12):return {'status':'FAIL','reason':'different fixed solver times'}
    if not np.allclose(initc,initg,rtol=0,atol=1e-8):return {'status':'FAIL','reason':'different seed markers'}
    radius=np.sqrt(np.mean(np.sum((initc-initc.mean(axis=0))**2,axis=1)))
    err=float(np.sqrt(np.mean((pc-pg)**2))/max(radius,1e-30))
    return {'status':'NUMERICAL_SCREEN_ONLY','normalized_component_rms_mismatch':err,'n_samples':len(tc),
            't_final':float(tc[-1]),'cpu_source':str(c),'gpu_source':str(g),
            'warning':'Passive tracer parity is not material-vorticity persistence, pressure closure, or Euler stability.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['preflight','plan','execute','compare'])
    p.add_argument('--out',default='external_euler');p.add_argument('--grid',type=int,default=48)
    p.add_argument('--time',type=float,default=.02);p.add_argument('--dt',type=float,default=.002)
    p.add_argument('--cpu-output');p.add_argument('--gpu-output')
    p.add_argument('--provider',choices=['a075','a077','both'],default='a075')
    p.add_argument('--core-factor',type=float,default=1.0);p.add_argument('--box-length',type=float,default=None)
    a=p.parse_args()
    path=Path(a.out);path.mkdir(parents=True,exist_ok=True)
    if a.action=='compare':
        if not a.cpu_output or not a.gpu_output:p.error('--cpu-output and --gpu-output required')
        ans=compare_euler_outputs(a.cpu_output,a.gpu_output)
        (path/'parity.json').write_text(json.dumps(ans,indent=2)+'\n');print(json.dumps(ans,indent=2));return
    pre=preflight(need_a077=a.provider in ('a077','both'));(path/'preflight.json').write_text(json.dumps(pre,indent=2)+'\n')
    if a.action=='preflight':print(json.dumps(pre,indent=2));return
    if pre['status']!='PREFLIGHT_PATHS_HASHES_OK_NOT_RUNTIME_CERTIFIED':
        print('[BLOCKED] pinned framework / Euler / A075 / A077 source not verified; no fake run',file=sys.stderr)
        sys.exit(3 if a.action=='execute' else 0)
    results=[]
    providers=('a075','a077') if a.provider=='both' else (a.provider,)
    for provider in providers:
        for backend in ('python_fp64','intel_xpu_fp32'):
            results.append(run_one(pre,provider,backend,path/provider/backend,a.grid,a.time,a.dt,execute=a.action=='execute',core_factor=a.core_factor,box_length=a.box_length))
            (path/'external_execution_ledger.json').write_text(json.dumps(results,indent=2)+'\n')
    if a.action=='execute':
        for provider in providers:
            parity=compare_euler_outputs(path/provider/'python_fp64',path/provider/'intel_xpu_fp32')
            (path/provider/'parity_report.json').write_text(json.dumps(parity,indent=2)+'\n')
        if any(x['state']!='EXECUTED' for x in results):sys.exit(3)
    print(json.dumps(results,indent=2))
if __name__=='__main__':main()
