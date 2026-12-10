"""Read exact ETG source-locked isolated Ruban run format; no Euler reimplementation."""
import json, hashlib, subprocess, sys
from pathlib import Path
import numpy as np
from .projection import analyze_curves

PINS={'experiment/euler3d.py':'e66cb8430d70e2738f6ddb2505d446c47b2a11cb71d9f6310ebbb2321748a063','experiment/ruban.py':'6c402e8f9928556f3593447ef85f7874d23f472f21d689261a30bafa623642f6'}
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p): return json.loads(Path(p).read_text(encoding='utf-8'))

def audit_run(root,source):
    root=Path(root).resolve(); source=Path(source).resolve()
    m=read(root/'OUTPUT_MANIFEST.json'); entries=m['files']; verified=set()
    if m['schema']!='SST-OUTPUT-HASHES-1' or not entries: raise ValueError('bad manifest')
    for key,h in entries.items():
        rel=key.replace('\\','/'); path=(root/rel).resolve()
        if root not in path.parents or not path.is_file() or sha(path)!=h: raise ValueError('missing/unsafe/hash mismatch: '+rel)
        verified.add(rel)
    def checked(rel):
        if rel not in verified: raise ValueError('not hashed: '+rel)
        return root/rel
    run=read(checked('RUN_MANIFEST.json'))
    if run.get('provider')!='a075' or run.get('case')!='ruban': raise ValueError('only isolated A075 Ruban supported; no guessed component cuts')
    if run.get('source_hashes',run.get('source_sha256'))!=PINS: raise ValueError('provider source pins mismatch')
    for rel,h in PINS.items():
        if sha(source/rel)!=h: raise ValueError('local provider source pin mismatch: '+rel)
    if run['schema']=='SST-EULER-XPU-TRAJECTORY-1':
        gpu=read(checked('GPU_BACKEND_EVIDENCE.json'))
        if run.get('version')!='v0.4.0' or run.get('framework_runtime_version')!='1.1.2' or run.get('framework_runtime_verified_files')!=163: raise ValueError('ETG runtime mismatch')
        if not (run.get('actual_xpu_run') is True and run.get('status')=='GPU_EXECUTED_SCREEN_ONLY' and run.get('preflight',{}).get('scientific_execution') is True and gpu.get('actual_backend')=='torch_xpu' and gpu.get('executed') is True and gpu.get('precision')=='FP32_COMPLEX64_FFT'): raise ValueError('not actual XPU evidence')
        backend='xpu'; precision='FP32_COMPLEX64_FFT; optional DD32 tracer addition only'
    elif run['schema']=='SST-EULER-TRAJECTORY-RESOLUTION-1':
        backend='cpu'; precision='CPU ETG legacy-format run; dtype not independently verified'
    else: raise ValueError('unknown ETG schema')
    # The ETG pins the code, but the actual Ruban seed also needs hash verification.
    trials=[]
    for rel in sorted(verified):
        if not rel.endswith('/trajectory.npz'): continue
        d=read(checked(rel.rsplit('/',1)[0]+'/diagnostics.json'))
        seed_hash=d['initial_provenance']['seed_sha256']; seed_dir=source/'inputs/ruban_t23'
        seeds=[p for p in seed_dir.iterdir() if p.is_file() and sha(p)==seed_hash]
        if len(seeds)!=1: raise ValueError('Ruban seed not uniquely verified')
        with np.load(checked(rel),allow_pickle=False) as z:
            x=z['positions_unwrapped_solver']; t=z['times_solver']; init=z['initial_seed_positions_solver']
        if x.ndim!=3 or x.shape[-1]!=3 or x.shape[0]!=len(t) or x.shape[1]<32 or x.shape[1]>256 or x.shape[1]!=len(init) or not np.isfinite(x).all() or not np.isfinite(t).all() or len(t)<2 or t[0]!=0 or not np.all(np.diff(t)>0) or not np.isclose(t[-1],run['t_final'],rtol=0,atol=1e-12) or not np.allclose(x[0],init,rtol=0,atol=1e-12*max(1.,float(np.max(np.abs(init))))): raise ValueError('bad trajectory shape/time/initial data')
        # Verify the exact pinned Ruban loader and original ordered markers, not merely a filename.
        script = '''import json,sys,numpy as np
from pathlib import Path
from experiment import ruban as rb
root=Path.cwd()
assert Path(rb.__file__).resolve()==root/'experiment/ruban.py'
p=root/'inputs/ruban_t23'/rb.PRIMARY
curve,_=rb.load_primary_seed(p)
curve=np.asarray(curve,dtype=float)
idx=np.linspace(0,len(curve)-1,int(sys.argv[1]),dtype=np.int64)
print(json.dumps({'seed':p.name,'markers':curve[idx].tolist()}))'''
        proc=subprocess.run([sys.executable,'-c',script,str(len(init))],cwd=source,capture_output=True,text=True,check=True,timeout=60)
        expected=json.loads(proc.stdout.strip().splitlines()[-1])
        if expected['seed']!=seeds[0].name or not np.array_equal(np.asarray(expected['markers']),init): raise ValueError('original Ruban marker identity/order mismatch')
        # ETG linspace integer sampling can duplicate vertices. Reject; never decimate silently.
        if any(len(np.unique(frame,axis=0))!=len(frame) for frame in x): raise ValueError('duplicate tracer points; rerun with admissible marker count')
        # Full trajectory screening; do not infer an isotopy between discrete snapshots.
        if len(t)>257: raise ValueError('v0.1.0 frame budget 257; use a shorter preregistered pilot')
        frames=[]
        for k,frame in enumerate(x):
            info=analyze_curves([frame]); frames.append({'index':k,'time_solver':float(t[k]),**info}); print(f'[{backend}] {rel} frame {k+1}/{len(t)} {info["status"]}',flush=True)
        ok=all(f['status']=='PASS' for f in frames); unchanged=ok and all(f['kh']==frames[0]['kh'] for f in frames)
        trials.append({'trajectory':rel,'trajectory_sha256':sha(root/rel),'seed_sha256':seed_hash,'seed_file':seeds[0].name,'marker_count':x.shape[1],'initial_positions_sha256':hashlib.sha256(np.ascontiguousarray(init,dtype='<f8').tobytes()).hexdigest(),'frames':frames,'sampled_status':'PASS' if unchanged else 'FAIL' if ok else 'UNRESOLVED','diagnostics':d})
    if not trials or len(trials)!=int(run.get('n_trials',run.get('trials',-1))): raise ValueError('missing trials')
    return {'backend':backend,'precision':precision,'run_manifest_sha256':sha(root/'RUN_MANIFEST.json'),'output_manifest_sha256':sha(root/'OUTPUT_MANIFEST.json'),'verified_files':len(verified),'configuration':{k:run.get(k) for k in ('n','grid','dt','t_final','core_factor','box_length','box_override','random_seed','seed','perturbation','initial_perturbation_relative_rms')},'trials':trials,'authority':'IMPORTED_HASH_VERIFIED_DIAGNOSTIC_NOT_INDEPENDENT_EXECUTION','source_dir':str(source),'run_dir':str(root)}
