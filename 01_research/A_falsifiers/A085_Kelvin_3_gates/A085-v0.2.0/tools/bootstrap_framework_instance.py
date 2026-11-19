"""Create-only Framework v1.1.2 CANONICAL_FROZEN instance template integration.

Refuses occupied catalog IDs; does not mutate registries or trigger FREEZE.
No physics/backend is marked PASS by a scaffold.
"""
from __future__ import annotations
import argparse,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kelvin3g.bridge import paths_from_env,verify_framework,verify_euler_sources,verify_seeds,digest

def id_present_in_json(path,catalog_id):
    if not path.is_file():raise FileNotFoundError(f'REGISTRY_MISSING {path}')
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    return bool(re.search(r'(?<![A-Za-z0-9])'+re.escape(catalog_id)+r'(?![A-Za-z0-9])',json.dumps(data)))

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--catalog-id',required=True)
    p.add_argument('--hierarchy-json',required=True);p.add_argument('--catalog-json',required=True)
    p.add_argument('--execute',action='store_true')
    args=p.parse_args(argv)
    if not re.fullmatch('A[0-9]{3,}',args.catalog_id):p.error('UNALLOCATED_A###_ID_REQUIRED')
    roots=paths_from_env();wb=roots['workbench'];euler=roots['euler']
    verify_seeds();verify_euler_sources(euler);fw=Path(verify_framework(euler)['root'])
    reg=[Path(args.hierarchy_json).resolve(),Path(args.catalog_json).resolve()]
    if [x.name for x in reg]!=['family_hierarchy.json','catalog_index.json']:raise ValueError('USE_CANONICAL_REGISTRY_NAMES')
    for file in reg:
        if id_present_in_json(file,args.catalog_id):raise ValueError('CATALOG_ID_ALREADY_EXISTS')
    dst=wb/'01_research/A_falsifiers'/f'{args.catalog_id}_kelvin_carrier_coherence_universality'/f'{args.catalog_id}-v0.2.0'
    if dst.exists():raise FileExistsError('EXISTING_INSTANCE_DESTINATION')
    cmd=[sys.executable,str(fw/'tools/new_falsifier.py'),args.catalog_id,'kelvin_carrier_coherence_universality',str(dst),'--profile','gpu','--version','v0.2.0']
    result={'status':'CREATE_ONLY_PLAN','destination':str(dst),'original_canonical_runtime':str(fw),'command':cmd,
            'ruban_manifest_sha256':digest(ROOT/'seeds/SEED_MANIFEST.json'),
            'science_status':'NOT_EXECUTED','framework_instance_freeze':'NOT_EXECUTED',
            'warning':'No full Euler DD32 solver, repeated encounters or physical K03 force available'}
    print(json.dumps(result,indent=2))
    if not args.execute:return 0
    subprocess.run(cmd,cwd=str(fw),check=True)
    for rel in ['kelvin3g','seeds','docs','configs','reference_attestations']:
        shutil.copytree(ROOT/rel,dst/rel,ignore=shutil.ignore_patterns('__pycache__','*.pyc','outputs'))
    # Preserve the official template files. Add a separate experiment adapter.
    experiment=dst/'experiment'
    if (experiment/'kelvin_science_adapter.py').exists():raise FileExistsError('KELVIN_ADAPTER_ALREADY_EXISTS')
    shutil.copy2(ROOT/'framework_integration/kelvin_science_adapter.py',experiment/'kelvin_science_adapter.py')
    shutil.copy2(ROOT/'framework_integration/KELVIN_GATE_PLAN.json',dst/'KELVIN_GATE_PLAN.json')
    shutil.copy2(ROOT/'framework_integration/KELVIN_SCIENCE_CONTRACT.json',dst/'KELVIN_SCIENCE_CONTRACT.json')
    (dst/'INSTALLATION_README_KELVIN.txt').write_text('Created from canonical Framework 1.1.2 generator; runtime copied by official tool.\n'
         'The original experiment/pipeline.py and backend_matrix.py remain placeholders.\n'
         'Integrate Kelvin adapter, pin physical backends, replace scientific report sections, and only then run official FREEZE.\n'
         'Until two actual scientific backends and full Euler DD32 exist: NOT_CERTIFIED.\n',encoding='utf-8')
    print('INSTANCE_CREATED_PRE_FREEZE; official source preserved; scientific gates not certified')
    return 0
if __name__=='__main__':raise SystemExit(main())
