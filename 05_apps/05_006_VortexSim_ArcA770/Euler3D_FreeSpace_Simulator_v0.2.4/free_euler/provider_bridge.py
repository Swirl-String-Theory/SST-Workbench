"""P1C: source-locked Euler Trajectory Generator result adapter.

Consumes UNMODIFIED CPU/GPU archive bytes; verifies all output hashes, compares
matched A075 trajectories, and optionally executes the real frozen provider
API preflight on the user's installed Windows source tree. This is NOT a
free-space/PDE or scientific stability certification.
"""
from __future__ import annotations
import hashlib, io, json, math, os, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath
import numpy as np

EXPECTED_SOURCE = {
    'experiment/euler3d.py':'e66cb8430d70e2738f6ddb2505d446c47b2a11cb71d9f6310ebbb2321748a063',
    'experiment/ruban.py':'6c402e8f9928556f3593447ef85f7874d23f472f21d689261a30bafa623642f6'
}
EXPECTED_CPU_SCHEMA='SST-EULER-TRAJECTORY-RESOLUTION-1'
EXPECTED_GPU_SCHEMA='SST-EULER-XPU-TRAJECTORY-1'

class ProviderEvidenceError(ValueError): pass

def sha256_bytes(blob:bytes)->str: return hashlib.sha256(blob).hexdigest()
def sha256_file(path:Path)->str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def verified_zip(path, sha_path=None):
    path=Path(path).expanduser().resolve()
    if not path.is_file():raise ProviderEvidenceError('ARCHIVE_MISSING '+str(path))
    digest=sha256_file(path)
    sha_path=Path(sha_path) if sha_path else Path(str(path)+'.sha256')
    if sha_path.is_file():
        tokens=sha_path.read_text(encoding='utf-8').split()
        if not tokens or tokens[0].lower()!=digest:
            raise ProviderEvidenceError('ARCHIVE_SHA256_MISMATCH '+str(path))
        sha_state='PASS'
    else: sha_state='NOT_SUPPLIED'
    with zipfile.ZipFile(path,'r') as z:
        if z.testzip() is not None:raise ProviderEvidenceError('ZIP_CRC_ERROR '+str(path))
        names=z.namelist()
        if len(names)!=len(set(names)):raise ProviderEvidenceError('DUPLICATE_ZIP_MEMBER')
        if any(p.startswith('/') or '\\' in p or '..' in PurePosixPath(p).parts for p in names):
            raise ProviderEvidenceError('UNSAFE_ZIP_MEMBER')
        if 'OUTPUT_MANIFEST.json' not in names or 'RUN_MANIFEST.json' not in names:
            raise ProviderEvidenceError('MISSING_REQUIRED_MANIFEST: expected OUTPUT_MANIFEST.json and RUN_MANIFEST.json from EulerTrajectoryResolutionGenerator v0.4.0; do not supply A075 falsifier output bundles')
        ledger=json.loads(z.read('OUTPUT_MANIFEST.json'))
        if ledger.get('schema')!='SST-OUTPUT-HASHES-1' or not isinstance(ledger.get('files'),dict):
            raise ProviderEvidenceError('UNSUPPORTED_OUTPUT_MANIFEST')
        files=ledger['files']; verified=0
        declared=set()
        for member,digest_expected in files.items():
            canonical=member.replace('\\','/')
            if canonical in declared or canonical not in names:raise ProviderEvidenceError('MISSING_OR_DUPLICATE_DECLARED_MEMBER '+canonical)
            declared.add(canonical)
            if not isinstance(digest_expected,str) or len(digest_expected)!=64:
                raise ProviderEvidenceError('INVALID_MEMBER_DIGEST '+canonical)
            if sha256_bytes(z.read(canonical))!=digest_expected.lower():
                raise ProviderEvidenceError('OUTPUT_MEMBER_HASH_MISMATCH '+canonical)
            verified+=1
        unexpected=set(names)-declared-{'OUTPUT_MANIFEST.json'}
        if unexpected:raise ProviderEvidenceError('UNHASHED_MEMBERS '+repr(sorted(unexpected)[:5]))
        manifest=json.loads(z.read('RUN_MANIFEST.json'))
        diag=json.loads(z.read('trial_0000/diagnostics.json'))
        gpu_backend_evidence=json.loads(z.read('GPU_BACKEND_EVIDENCE.json')) if 'GPU_BACKEND_EVIDENCE.json' in names else None
        framework_gates=json.loads(z.read('FRAMEWORK_DIAGNOSTIC_GATE_LEDGER.json')) if 'FRAMEWORK_DIAGNOSTIC_GATE_LEDGER.json' in names else None
        with np.load(io.BytesIO(z.read('trial_0000/trajectory.npz')),allow_pickle=False) as npz:
            arrays={name:np.array(npz[name]) for name in ('times_solver','positions_unwrapped_solver','velocity_solver','initial_seed_positions_solver')}
    return {'archive':str(path),'archive_sha256':digest,'sha256_companion':sha_state,
            'output_members_verified':verified,'manifest':manifest,'diagnostics':diag,'arrays':arrays,
            'gpu_backend_evidence':gpu_backend_evidence,'framework_gates':framework_gates}

def _must(condition,tag):
    if not condition:raise ProviderEvidenceError(tag)

def _numeric_equal(a,b,rtol=0,atol=1e-12):
    return a is not None and b is not None and bool(np.isclose(float(a),float(b),rtol=rtol,atol=atol))

def analyze(cpu,gpu):
    c=cpu['manifest']; g=gpu['manifest']
    _must(c.get('schema')==EXPECTED_CPU_SCHEMA,'WRONG_CPU_SCHEMA')
    _must(g.get('schema')==EXPECTED_GPU_SCHEMA,'WRONG_GPU_SCHEMA')
    _must(c.get('provider')==g.get('provider')=='a075','WRONG_PROVIDER')
    _must(c.get('case')==g.get('case')=='ruban','WRONG_GEOMETRY')
    _must(c.get('source_sha256')==g.get('source_hashes')==EXPECTED_SOURCE,'A075_SOURCE_PIN_MISMATCH')
    _must(c.get('source_root_recorded')==g.get('source_root'),'PROVIDER_SOURCE_ROOT_MISMATCH')
    _must(c.get('n')==g.get('n')==g.get('grid'),'GRID_MISMATCH')
    _must(c.get('steps')==g.get('steps'),'STEP_COUNT_MISMATCH')
    _must(_numeric_equal(c.get('dt'),g.get('dt')),'TIMESTEP_MISMATCH')
    _must(_numeric_equal(c.get('t_final'),g.get('t_final')),'FINAL_TIME_MISMATCH')
    _must(c.get('trials')==g.get('n_trials')==1,'TRIAL_COUNT_MISMATCH')
    _must(c.get('seed')==g.get('random_seed'),'RANDOM_SEED_MISMATCH')
    _must(_numeric_equal(c.get('core_factor'),g.get('core_factor')),'CORE_FACTOR_MISMATCH')
    _must(_numeric_equal(c.get('initial_perturbation_relative_rms'),g.get('perturbation')),'PERTURBATION_MISMATCH')
    _must(g.get('actual_xpu_run') is True and g.get('preflight',{}).get('actual_xpu') is True,'GPU_NOT_ACTUALLY_EXECUTED')
    _must(g.get('precision')=='fp32','GPU_PRECISION_UNEXPECTED')
    ev=gpu['gpu_backend_evidence']
    _must(isinstance(ev,dict) and ev.get('executed') is True and ev.get('actual_backend')=='torch_xpu','GPU_EVIDENCE_NOT_EXECUTED')
    _must(ev.get('precision')=='FP32_COMPLEX64_FFT' and ev.get('solver_input_sha256')==EXPECTED_SOURCE,'GPU_EVIDENCE_MISMATCH')
    fw=gpu['framework_gates']
    if fw is not None:
        _must(fw.get('schema')=='SST-EXTERNAL-TOOL-DIAGNOSTIC-GATES-1','FRAMEWORK_GATE_LEDGER_SCHEMA_MISMATCH')
        _must(fw.get('official_falsifier_CERTIFY')=='NOT_EXECUTED','UNEXPECTED_FRAMEWORK_CERTIFY')
        statuses={x['gate']:x['status'] for x in fw.get('gates',[]) if isinstance(x,dict) and 'gate' in x and 'status' in x}
        _must(statuses.get('TG0')=='PASS' and statuses.get('TG1')=='PASS','FRAMEWORK_GATE_SOURCE_NOT_PASS')
        _must(statuses.get('TG3')!='PASS' and statuses.get('TG4')!='PASS' and statuses.get('TG5')!='PASS','UNSUPPORTED_PHYSICS_CERTIFICATION')
    _must(g.get('framework_runtime_version')=='1.1.2' and g.get('framework_runtime_verified_files')==163,'FRAMEWORK_EVIDENCE_MISMATCH')
    cs=cpu['diagnostics']['initial_provenance'];gs=gpu['diagnostics']['initial_provenance']
    _must(cs['seed_sha256']==gs['seed_sha256'],'SEED_HASH_MISMATCH')
    _must(_numeric_equal(cs['geometry_source'].get('B0'),77/500) and _numeric_equal(gs['geometry_source'].get('B0'),77/500),'RUBAN_B0_MISMATCH')
    # Trust no copied PASS labels: compare underlying arrays, require equal solver time sequence.
    a=cpu['arrays'];b=gpu['arrays'];
    for key in a:
        _must(a[key].shape==b[key].shape,'ARRAY_SHAPE_MISMATCH '+key)
        _must(np.isfinite(a[key]).all() and np.isfinite(b[key]).all(),'NONFINITE_ARRAY '+key)
    _must(np.array_equal(a['times_solver'],b['times_solver']),'TIME_SAMPLES_MISMATCH')
    _must(np.allclose(a['initial_seed_positions_solver'],b['initial_seed_positions_solver'],rtol=0,atol=1e-6),'TRACER_INITIALIZATION_MISMATCH')
    def cmp(key):
        delta=a[key]-b[key]
        denominator=np.linalg.norm(a[key][-1].ravel())
        return {'relative_l2_final':float(np.linalg.norm(delta[-1].ravel())/max(float(denominator),1e-30)),
                'max_absolute_over_history':float(np.max(np.abs(delta)))}
    result={'manifest_and_source_match':'PASS','archived_execution':'PASS_CPU_AND_INTEL_XPU',
            'provider':'a075','geometry':'ruban','grid_n':c['n'],'dt_solver':c['dt'],
            't_final_solver':c['t_final'],'steps':c['steps'],'seed_sha256':cs['seed_sha256'],
            'B0':float(cs['geometry_source']['B0']),'precision':{'cpu':'float64','gpu':'fp32'},
            'positions':cmp('positions_unwrapped_solver'),'velocities':cmp('velocity_solver'),
            'cpu_diagnostics':cpu['diagnostics'],'gpu_diagnostics':gpu['diagnostics'],
            'cpu_source_root':c['source_root_recorded'],
            'framework_archive_gates':gpu['framework_gates'],
            'gpu_backend_execution_evidence':gpu['gpu_backend_evidence'],
            'free_space_field_parity':'NOT_EXECUTED',
            'full_velocity_vorticity_field_parity':'NOT_EXECUTED_NO_FIELD_SNAPSHOTS',
            'space_convergence':'NOT_EXECUTED','time_convergence':'NOT_EXECUTED',
            'physics_stability':'UNRESOLVED','periodic_vs_free_space_equivalence':'NOT_CLAIMED'}
    return result

def provider_runtime_check(generator_root=None,source_root=None,grid=48):
    """Execute canonical source verification and the REAL A075 Adapter, fail-closed.
    No new Euler simulation time step here: Adapter creates the original initial field.
    """
    gen=Path(generator_root or os.environ.get('SST_EULER_GENERATOR','')).expanduser() if generator_root or os.environ.get('SST_EULER_GENERATOR') else None
    src=Path(source_root).expanduser() if source_root else None
    result={'generator_source':'NOT_EXECUTED','framework_source':'NOT_EXECUTED',
            'framework_api':'NOT_EXECUTED','generator_adapter_api':'NOT_EXECUTED'}
    if gen is None:return result
    if not gen.is_dir():raise ProviderEvidenceError('GENERATOR_ROOT_MISSING '+str(gen))
    canonical=Path(os.environ.get('SST_CANONICAL_FRAMEWORK',str(gen))).expanduser()
    if canonical.resolve()!=gen.resolve():raise ProviderEvidenceError('FRAMEWORK_ROOT_EXPECTED_GENERATOR_TOPLEVEL')
    for name,cmd in (('generator_source','verify_source.py'),('framework_source','framework_preflight.py')):
        run=subprocess.run([sys.executable,cmd],cwd=gen,text=True,capture_output=True,timeout=180)
        if run.returncode:raise ProviderEvidenceError(name+' FAILED '+(run.stdout+run.stderr)[-1400:])
        result[name]='PASS'
        result[name+'_stdout_tail']=run.stdout[-1000:]
    import_snippet=(
       'import json,sys;'
       'from framework_bootstrap import load_framework;'
       'root=load_framework();'
       'from resolver.adapters import Adapter,check_source;'
       'from pathlib import Path;'
       'src=Path(sys.argv[1]);'
       'hashes=check_source("a075",src);'
       'adapter=Adapter("a075",src,int(sys.argv[2]),a075_geometry="ruban");'
       'print(json.dumps({"framework_root":str(root),"source_hashes":hashes,'
       '"seed_sha256":adapter.seed_sha,"grid_n":int(sys.argv[2])}))'
    )
    if src is not None:
        if not src.is_dir():raise ProviderEvidenceError('A075_SOURCE_ROOT_MISSING '+str(src))
        run=subprocess.run([sys.executable,'-c',import_snippet,str(src.resolve()),str(grid)],cwd=gen,text=True,capture_output=True,timeout=180)
        if run.returncode:raise ProviderEvidenceError('PROVIDER_ADAPTER_EXECUTION_FAILED '+(run.stdout+run.stderr)[-1400:])
        result['generator_adapter_api']='PASS'
        result['framework_api']='PASS'
        try:result['provider_api_evidence']=json.loads(run.stdout.strip().splitlines()[-1])
        except Exception as exc:raise ProviderEvidenceError('PROVIDER_ADAPTER_INVALID_EVIDENCE '+run.stdout[-800:]) from exc
        _must(result['provider_api_evidence']['source_hashes']==EXPECTED_SOURCE,'LIVE_SOURCE_PIN_MISMATCH')
    else:
        run=subprocess.run([sys.executable,'-c','from framework_bootstrap import load_framework;load_framework();from resolver.adapters import Adapter,check_source;print("PASS")'],cwd=gen,text=True,capture_output=True,timeout=180)
        if run.returncode:raise ProviderEvidenceError('FRAMEWORK_API_IMPORT_FAILED '+(run.stdout+run.stderr)[-900:])
        result['framework_api']='PASS'
    return result

def ingest(cpu_archive,gpu_archive,output_dir,generator_root=None,source_root=None,require_live=False):
    output_dir=Path(output_dir)
    if output_dir.exists():raise ProviderEvidenceError('OUTPUT_ALREADY_EXISTS '+str(output_dir))
    cpu=verified_zip(cpu_archive);gpu=verified_zip(gpu_archive)
    info=analyze(cpu,gpu)
    source_root=source_root or (Path(info['cpu_source_root']) if generator_root else None)
    live=provider_runtime_check(generator_root,source_root,grid=info['grid_n'])
    if live.get('generator_adapter_api')=='PASS':
        _must(live['provider_api_evidence']['seed_sha256']==info['seed_sha256'],'LIVE_SEED_HASH_MISMATCH')
    if require_live and live.get('generator_adapter_api')!='PASS':raise ProviderEvidenceError('LIVE_PROVIDER_API_REQUIRED_BUT_NOT_EXECUTED')
    output_dir.mkdir(parents=True,exist_ok=False)
    compact={k:v for k,v in info.items() if k not in ('cpu_diagnostics','gpu_diagnostics')}
    result={'schema':'SST-EULER-FREESPACE-P1C-1','project_version':'v0.2.1',
            'cpu_evidence':{k:v for k,v in cpu.items() if k not in ('manifest','diagnostics','arrays')},
            'gpu_evidence':{k:v for k,v in gpu.items() if k not in ('manifest','diagnostics','arrays')},
            'matched_run':compact,'official_runtime_checks':live,
            'evidence_role':'PERIODIC_GENERATOR_REFERENCE_NOT_FREE_SPACE_EULER',
            'P1C_archive_ingestion':'PASS','P1C_live_provider_adapter':'PASS' if live['generator_adapter_api']=='PASS' else 'NOT_EXECUTED',
            'scientific_certification':'UNRESOLVED'}
    (output_dir/'provider_ingest.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),encoding='utf-8')
    for label,item in (('cpu',cpu),('gpu',gpu)):
        (output_dir/(label+'_output_hashes.json')).write_text(json.dumps({'archive_sha256':item['archive_sha256'],
                'verified_members':item['output_members_verified'],'sha256_companion':item['sha256_companion']},indent=2),encoding='utf-8')
        (output_dir/(label+'_run_manifest.json')).write_text(json.dumps(item['manifest'],indent=2),encoding='utf-8')
        (output_dir/(label+'_diagnostics.json')).write_text(json.dumps(item['diagnostics'],indent=2),encoding='utf-8')
    if gpu['framework_gates'] is not None:
        (output_dir/'gpu_framework_gate_ledger.json').write_text(json.dumps(gpu['framework_gates'],indent=2),encoding='utf-8')
    if gpu['gpu_backend_evidence'] is not None:
        (output_dir/'gpu_backend_evidence.json').write_text(json.dumps(gpu['gpu_backend_evidence'],indent=2),encoding='utf-8')
    ledger={'P0_generator_source':live['generator_source'],'P0_framework_source':live['framework_source'],
            'P1_framework_api':live['framework_api'],'P1_generator_adapter_api':live['generator_adapter_api'],
            'P1C_archived_provider_ingest':'PASS','P1C_live_provider_api':result['P1C_live_provider_adapter'],
            'P1C_complete':'PASS' if live['generator_adapter_api']=='PASS' else 'BLOCKED_LIVE_API_NOT_RUN',
            'AS06_trajectory_screening':'EXECUTED_PERIODIC_PROVIDER_CPU_FP64_INTEL_FP32',
            'AS06_full_field_parity':'NOT_EXECUTED_NO_FULL_FIELD_DATA',
            'matched_grid_campaign_N48_64_80_96':'NOT_EXECUTED',
            'scientific_status':'UNRESOLVED_NOT_CERTIFIED'}
    (output_dir/'result_ledger.json').write_text(json.dumps(ledger,indent=2,sort_keys=True),encoding='utf-8')
    return result
