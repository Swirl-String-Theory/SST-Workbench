#!/usr/bin/env python3
"""Find an EXISTING Euler Trajectory Resolution Generator v0.4.0 installation.

This is a versioned local SOURCE LOCATOR, not a scientific solver integration.
Does not modify anything, access a remote framework, or accept a different version.
"""
from __future__ import annotations
import argparse, json, os, hashlib, sys
from collections import deque
from pathlib import Path

ROOT=Path(__file__).resolve().parent
CFG=ROOT/'configs/euler_generator_v0.4.0.json'
SKIP={'.git','.venv','venv','__pycache__','.pytest_cache','node_modules','dist','build','outputs','private'}

def discover(path:Path, desired:str, *, max_directories:int=15000):
    matches=[];seen=0;pending=deque([path])
    while pending:
        folder=pending.popleft()
        if not folder.is_dir() or folder.is_symlink():continue
        seen+=1
        if seen>max_directories:
            return matches,False,seen
        if folder.name.casefold()==desired.casefold():
            matches.append(folder.resolve())
            continue
        try:
            with os.scandir(folder) as scan:
                for obj in scan:
                    if obj.is_dir(follow_symlinks=False) and obj.name.casefold() not in SKIP and not obj.name.endswith('-outputs'):
                        pending.append(Path(obj.path))
        except (OSError,PermissionError):
            continue
    return matches,True,seen

def locate(*,explicit=None,workbench_root=None):
    config=json.loads(CFG.read_text(encoding='utf8'))
    desired=config['expected_extracted_basename']
    home=Path(workbench_root or os.environ.get('SST_WORKBENCH_ROOT') or config['workbench_root'])
    override=explicit or os.environ.get(config['environment_override']) or config.get('explicit_installation_directory')
    observed=[];complete=True
    if override:
        p=Path(os.path.expandvars(str(override)))
        if p.is_absolute():
            observed=[p.resolve()] if p.is_dir() else []
            method='explicit_absolute_path'
        else:
            # The previously recorded env var may contain only the release basename;
            # it is NOT an absolute usable path. Search Workbench for that basename.
            if p.name.casefold()!=desired.casefold():
                return {'status':'BLOCKED','reason':'relative_override_is_not_expected_release_basename', 'given':str(override), 'required':desired}
            observed,complete,_=discover(home,desired)
            method='relative_name_resolved_under_workbench'
    else:
        observed,complete,_=discover(home,desired)
        method='auto_discovered_under_workbench'
    observed=sorted(set(observed))
    if not complete:
        return {'status':'BLOCKED','reason':'search_limit_exceeded','root':str(home),'found_count':len(observed)}
    if not observed:
        return {'status':'NOT_FOUND','reason':'generator_is_not_installed_at_configured_or_discoverable_path',
                'workbench_root':str(home),'expected_basename':desired,
                'suggestion':f'set SST_EULER_GENERATOR to the full directory path of {desired}'}
    if len(observed)!=1:
        return {'status':'AMBIGUOUS','reason':'more_than_one_version_matching_generator_directory',
                'paths':[str(x) for x in observed]}
    path=observed[0]
    if path.name.casefold()!=desired.casefold():
        return {'status':'VERSION_MISMATCH','path':str(path),'required_directory_basename':desired}
    # A name alone does NOT demonstrate correct version or functional installation.
    evidence=[]
    for name in ('RELEASE_INFO.json','pyproject.toml','setup.py','README.md','README.txt','run_all.cmd'):
        q=path/name
        if q.is_file():evidence.append({'path':name,'sha256':hashlib.sha256(q.read_bytes()).hexdigest()})
    if not evidence:
        return {'status':'UNQUALIFIED','reason':'directory_name_matches_but_has_no_identifiable_source_files','path':str(path)}
    return {'status':'FOUND_PATH_ONLY','path':str(path),'method':method,'file_receipts':evidence,
            'version_from_directory':'v0.4.0','api_integration':'NOT_IMPLEMENTED','scientific_admission':False}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--path',help='verified local install directory, not source ZIP')
    ap.add_argument('--workbench-root')
    args=ap.parse_args();result=locate(explicit=args.path,workbench_root=args.workbench_root)
    print(json.dumps(result,indent=2))
    return 0 if result['status']=='FOUND_PATH_ONLY' else 4
if __name__=='__main__':raise SystemExit(main())
