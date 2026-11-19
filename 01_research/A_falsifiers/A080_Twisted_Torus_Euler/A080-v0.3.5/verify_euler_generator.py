#!/usr/bin/env python3
"""Verify the *actual* Euler Trajectory Resolution Generator v0.4.0 files.

The source list is from the user-supplied v0.4.0 archive, NOT from an online
package. This script does not elevate a valid path into physical certification.
"""
from __future__ import annotations
import argparse,hashlib,json,os
from pathlib import Path
from collections import deque

ROOT=Path(__file__).resolve().parent
CFG=ROOT/'configs/euler_generator_v0.4.0.json'
EMBED=ROOT/'_euler_generator_v0.4.0'
SKIP={'.git','.venv','venv','__pycache__','.pytest_cache','node_modules','dist','build','outputs','private'}

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def discover(path,basename,max_directories=15000):
    matches=[];pending=deque([Path(path)]);seen=0
    while pending:
        p=pending.popleft()
        if not p.is_dir() or p.is_symlink():continue
        seen+=1
        if seen>max_directories:return matches,False
        if p.name.casefold()==basename.casefold():
            matches.append(p.resolve());continue
        try:
            with os.scandir(p) as scan:
                for item in scan:
                    if item.is_dir(follow_symlinks=False) and item.name.casefold() not in SKIP and not item.name.endswith('-outputs'):
                        pending.append(Path(item.path))
        except OSError:continue
    return matches,True

def verify_manifest(p, *, exhaustive=True):
    """Reads the v0.4.0 source's own manifest; verifies 208 files when exhaustive."""
    p=Path(p);f=p/'SOURCE_FILE_MANIFEST.json'
    if not f.is_file():return {'status':'MANIFEST_ABSENT','path':str(p)}
    try:
        m=json.loads(f.read_text('utf-8'))
        if m.get('version')!='v0.4.0' or m.get('schema')!='SOURCE-HASH-2':
            return {'status':'MANIFEST_WRONG_VERSION','path':str(p)}
        expected=m['entries'];selected=expected if exhaustive else {k:expected[k] for k in ('resolver/run.py','resolver/adapters.py','resolver/__init__.py')}
        errors=[]
        for rel,h in selected.items():
            f=p/rel
            if not f.is_file() or digest(f)!=h:errors.append(rel)
        return {'status':'VERIFIED' if not errors else 'INVALID','path':str(p),'count':len(selected),
                'source_manifest_sha256':digest(p/'SOURCE_FILE_MANIFEST.json'), 'errors':errors}
    except (OSError,ValueError,KeyError) as e:
        return {'status':'INVALID','path':str(p),'error':str(e)}

def verify_bundled():
    m=json.loads((EMBED/'EMBEDDED_SOURCE_RECEIPTS.json').read_text('utf-8'))
    failures=[]
    for rel,h in m['subset_files'].items():
        f=EMBED/rel
        if not f.is_file() or digest(f)!=h:failures.append(rel)
    return {'status':'VERIFIED_SUBSET' if not failures else 'INVALID','path':str(EMBED),
            'count':len(m['subset_files']),'errors':failures,
            'authority':'ONE_STEP_REFERENCE_ONLY_NOT_FULL_GENERATOR_PROVIDER'}

def locate(*,explicit=None,workbench_root=None):
    cfg=json.loads(CFG.read_text('utf-8'));desired=cfg['expected_extracted_basename']
    # Explicit workbench_root is the test/discovery scope; it must NEVER be
    # overridden by an inherited SST_EULER_GENERATOR from a user shell.
    override=explicit if explicit is not None else (None if workbench_root is not None else
        os.environ.get('SST_EULER_GENERATOR') or cfg.get('explicit_installation_directory'))
    base=Path(workbench_root or os.environ.get('SST_WORKBENCH_ROOT') or cfg['workbench_root'])
    if override:
        p=Path(os.path.expandvars(str(override)))
        if p.is_dir(): observed=[p.resolve()]
        elif p.name.casefold()==desired.casefold() and not p.is_absolute():
            observed,complete=discover(base,desired)
            if not complete:return {'status':'BLOCKED','reason':'search_limit_exceeded'}
        else:observed=[]
    else:
        observed,complete=discover(base,desired)
        if not complete:return {'status':'BLOCKED','reason':'search_limit_exceeded'}
    observed=sorted(set(observed))
    if not observed:return {'status':'NOT_FOUND','required':desired,'searched_root':str(base)}
    if len(observed)>1:return {'status':'AMBIGUOUS','paths':[str(x) for x in observed]}
    p=observed[0]
    if p.name.casefold()!=desired.casefold():return {'status':'VERSION_MISMATCH','path':str(p)}
    if (p/'SOURCE_FILE_MANIFEST.json').is_file():
        v=verify_manifest(p)
        return {**v, 'status':'SOURCE_MANIFEST_QUALIFIED' if v['status']=='VERIFIED' else 'UNQUALIFIED',
                'api_integration':'RK4_SHARED_REFERENCE_ADAPTER_ONLY' if v['status']=='VERIFIED' else 'BLOCKED'}
    # Legacy minimal fixtures only: location evidence, NOT a qualified source.
    evidence=[]
    for name in ('RELEASE_INFO.json','pyproject.toml','setup.py','README.md','README.txt','README_NL.md','run_all.cmd'):
        f=p/name
        if f.is_file():evidence.append({'path':name,'sha256':digest(f)})
    if not evidence:return {'status':'UNQUALIFIED','path':str(p),'reason':'no_valid_source_manifest_or_identifiable_files'}
    return {'status':'FOUND_PATH_ONLY','path':str(p),'file_receipts':evidence,
            'api_integration':'NOT_QUALIFIED','scientific_admission':False}

def main():
    p=argparse.ArgumentParser();p.add_argument('--path');p.add_argument('--workbench-root');args=p.parse_args()
    external=locate(explicit=args.path,workbench_root=args.workbench_root)
    bundled=verify_bundled()
    eligible=external['status']=='SOURCE_MANIFEST_QUALIFIED' or bundled['status']=='VERIFIED_SUBSET'
    verdict={'schema':'A080-EULER-GENERATOR-API-SOURCE-PROVENANCE-1','external':external,'bundled':bundled,
             'usable_for_reference':eligible,'full_a080_provider_supported':False,
             'api_scope':'v0.4.0 resolver.run.rk4_shared called with A080 reference adapter for one Euler/tracer RK4 step',
             'production_cpp_gpu_full_unchanged':True}
    print(json.dumps(verdict,indent=2));return 0 if eligible else 4
if __name__=='__main__':raise SystemExit(main())
