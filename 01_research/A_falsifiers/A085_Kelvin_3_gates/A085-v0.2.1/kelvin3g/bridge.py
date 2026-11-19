"""Read-only, fail-closed verifier of exact Workbench dependencies.

Upstream metadata are independent from science. A frozen framework ≠ a qualified Euler solver.
"""
from __future__ import annotations
import os, json, hashlib, importlib.util
from pathlib import Path
import numpy as np
PACKAGE=Path(__file__).resolve().parents[1]
WB_DEFAULT=Path(r'C:\workspace\projects\SST-Workbench')

def digest(p:Path)->str:
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()

def paths_from_env(env=None):
    env=os.environ if env is None else env
    wb=Path(env.get('SST_WORKBENCH_ROOT',str(WB_DEFAULT)))
    euler=Path(env['SST_EULER_GENERATOR']) if env.get('SST_EULER_GENERATOR') else None
    a075=Path(env.get('SST_A075_ROOT',str(wb/'01_research/A_falsifiers/A075_hydrodynamische_resonante_invanging/A075-v0.2.9')))
    app=Path(env.get('SST_PDF_VISUALIZER',str(wb/'05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer/app_07-v0.2.0')))
    framework=Path(env['SST_FRAMEWORK_ROOT']) if env.get('SST_FRAMEWORK_ROOT') else (euler/'_sst_runtime' if euler else None)
    return {'workbench':wb,'euler':euler,'framework':framework,'a075':a075,'app07':app}

def verify_seeds(seeds_root=None):
    folder=Path(seeds_root or PACKAGE/'seeds')
    manifest_path=folder/'SEED_MANIFEST.json'
    data=json.loads(manifest_path.read_text(encoding='utf-8'))
    if data.get('exact_parameters',{}).get('B0')!='0.154':raise ValueError('RUBAN_PARAMETER_DRIFT')
    records=[]
    for item in data['files']:
        path=folder/item['filename']
        if not path.is_file():raise FileNotFoundError(f'RUBAN_SEED_MISSING: {path}')
        sha=digest(path)
        if sha!=item['sha256']:raise ValueError(f'RUBAN_SEED_HASH_MISMATCH: {path.name}')
        xyz=np.loadtxt(path,usecols=(0,1,2),dtype=np.float64)
        if xyz.shape!=(item['n_vertices'],3):raise ValueError('RUBAN_SEED_BAD_SHAPE')
        torus=np.sqrt(xyz[:,0]**2+xyz[:,1]**2)
        radial=np.sqrt((torus-1)**2+xyz[:,2]**2)
        err=float(np.max(np.abs(radial-0.154)))
        if err>5e-12:raise ValueError('RUBAN_TORUS_RESIDUAL')
        sep=np.linalg.norm(np.roll(xyz,-1,axis=0)-xyz,axis=1)
        records.append({'file':path.name,'sha256':sha,'n':len(xyz),'torus_residual_max':err,'segment_ratio':float(sep.max()/sep.min()),'role':item['role']})
    return {'status':'PASS','nature':'GEOMETRIC_SOURCE_INTEGRITY_ONLY','records':records,'manifest_sha256':digest(manifest_path)}

def verify_euler_sources(euler):
    if not euler or not (euler/'resolver/run.py').is_file():raise FileNotFoundError('EULER_GENERATOR_v0.4.0_MISSING')
    ref=json.loads((PACKAGE/'reference_attestations/EULER_SOURCE_FILE_MANIFEST.json').read_text())
    if ref.get('version')!='v0.4.0':raise ValueError('EXPECTED_EULER_VERSION_INVALID')
    # Match source-critical files in actual v0.4.0 declaration; avoid mutable substitutes.
    relative=['FRAMEWORK_CANONICAL_FREEZE.json','framework_bootstrap.py','resolver/run.py','resolver/gpu_run.py','resolver/gpu_core.py','resolver/adapters.py']
    ok={}
    for rel in relative:
        if rel not in ref['entries']:raise ValueError(f'EULER_MANIFEST_MISSING_{rel}')
        p=euler/rel
        if not p.is_file():raise FileNotFoundError(f'EULER_SOURCE_FILE_MISSING {p}')
        found=digest(p)
        if found!=ref['entries'][rel]:raise ValueError(f'EULER_SOURCE_DRIFT {rel}')
        ok[rel]=found
    return {'status':'PASS','source_identity':'HASH_MATCHED_MANIFEST_REFERENCE','checked':ok,'external_manifest_sha256':digest(PACKAGE/'reference_attestations/EULER_SOURCE_FILE_MANIFEST.json')}

def verify_framework(euler):
    """Delegate authoritative 163-file verification to original ETRG bootstrap."""
    path=euler/'framework_bootstrap.py'
    if not path.is_file():raise FileNotFoundError('EULER_FRAMEWORK_BOOTSTRAP_MISSING')
    spec=importlib.util.spec_from_file_location('kelvin_frozen_framework_verifier',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    verified=module.resolve_framework_root()
    expected=(euler/'_sst_runtime').resolve()
    if Path(verified)!=expected:raise ValueError('WRONG_FRAMEWORK_SOURCE_ROOT')
    freeze=json.loads((euler/'FRAMEWORK_CANONICAL_FREEZE.json').read_text())
    expected_freeze=json.loads((PACKAGE/'reference_attestations/FRAMEWORK_CANONICAL_FREEZE.json').read_text())
    if freeze!=expected_freeze:raise ValueError('FRAMEWORK_FREEZE_ATTESTATION_DRIFT')
    return {'status':'PASS','version':'1.1.2','source_status':'CANONICAL_FROZEN','scope':'SOURCE_TECHNICAL_ONLY',
            'root':str(verified),'verified_source_files':163,'physical_certification':'NOT_EVALUATED',
            'package_manifest_sha256':freeze['package_manifest_sha256'],
            'attestation_sha256':digest(euler/'FRAMEWORK_CANONICAL_FREEZE.json')}

def verify_a075(euler,a075):
    if not a075.is_dir():raise FileNotFoundError('A075_v0.2.9_MISSING')
    import importlib,sys
    root=str(euler.resolve())
    if root not in sys.path:sys.path.insert(0,root)
    adapters=importlib.import_module('resolver.adapters')
    if Path(adapters.__file__).resolve()!= (euler/'resolver/adapters.py').resolve():raise RuntimeError('WRONG_EULER_ADAPTER_IMPORT')
    checks=adapters.check_source('a075',a075.resolve())
    # v0.4.0 Adapter pins the A075-v0.2.9 source including actual seed loader.
    import importlib.util
    rb=a075/'experiment/ruban.py'
    spec=importlib.util.spec_from_file_location('kelvin_a075_ruban_settings',rb)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    seed=a075/'inputs/ruban_t23'/mod.PRIMARY
    if not seed.is_file():raise FileNotFoundError(f'A075_RUBAN_SEED_MISSING {seed}')
    origin=digest(seed)
    permitted={r['sha256'] for r in json.loads((PACKAGE/'seeds/SEED_MANIFEST.json').read_text())['files']}
    if origin not in permitted:raise ValueError('A075_RUBAN_SEED_NOT_IN_APPROVED_CANONICAL_SET')
    return {'status':'PASS','source_hashes':checks,'seed_path':str(seed),'seed_sha256':origin,'claim':'A075 SOURCE_AND_GEOMETRY_ONLY'}

def verify_app07(app):
    if not (app/'app07/__main__.py').is_file():raise FileNotFoundError('APP07_V0.2.0_MISSING')
    schema=app/'app07/schemas/report_contract_v1.schema.json'
    if not schema.is_file():raise FileNotFoundError('APP07_SCHEMA_MISSING')
    if digest(schema)!=digest(PACKAGE/'reference_attestations/app07_report_contract_v1.schema.json'):
        raise ValueError('APP07_SCHEMA_DRIFT')
    return {'status':'PASS','app_version':'v0.2.0','schema_sha256':digest(schema),'authority':'REPORT_ONLY'}

def preflight(env=None):
    roots=paths_from_env(env);res={'schema':'KELVIN-SOURCE-PREFLIGHT-2','paths':{k:str(v) if v else None for k,v in roots.items()},'checks':{},'status':'BLOCKED','claims':{'framework_technical':'NOT_VERIFIED','euler_gpu_evolution_precision':'FP32_COMPLEX64','gpu_dd32_scope':'TRACER_POSITION_ONLY','gates':'NOT_EVALUATED'}}
    tasks=[('ruban_seeds',lambda:verify_seeds()),('euler',lambda:verify_euler_sources(roots['euler'])),('framework',lambda:verify_framework(roots['euler'])),('a075',lambda:verify_a075(roots['euler'],roots['a075'])),('app07',lambda:verify_app07(roots['app07']))]
    for name,fn in tasks:
        try:res['checks'][name]=fn()
        except Exception as exc:res['checks'][name]={'status':'BLOCKED','error':type(exc).__name__,'detail':str(exc)}
    res['status']='READY_FOR_DIAGNOSTIC_RUN' if all(x['status']=='PASS' for x in res['checks'].values()) else 'BLOCKED'
    if res['checks']['framework']['status']=='PASS':res['claims']['framework_technical']='CANONICAL_SOURCE_VERIFIED_THIS_HOST'
    return res
