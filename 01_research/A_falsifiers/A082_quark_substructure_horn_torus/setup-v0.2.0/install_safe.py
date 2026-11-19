"""Safe A082-v0.2.0 new-version installer. Never overwrites existing families/versions."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

FAMILY='A082_quark_substructure_horn_torus'
VERSION='A082-v0.2.0'

def main(argv=None):
    p=argparse.ArgumentParser(description='Install A082-v0.2.0 as NEW version, never overwrite')
    p.add_argument('--workbench-root',default=os.environ.get('SST_WORKBENCH_ROOT',r'C:\workspace\projects\SST-Workbench'))
    p.add_argument('--dry-run',action='store_true')
    args=p.parse_args(argv)
    root=Path(args.workbench_root).resolve()
    family_root=root/'01_research'/'A_falsifiers'
    if not family_root.is_dir():raise SystemExit('REFUSED: Workbench falsifiers directory missing: '+str(family_root))
    candidates=list(family_root.glob('A082_*'))
    conflict=[q for q in candidates if q.name!=FAMILY]
    if conflict:raise SystemExit('REFUSED: A082 catalog identity collision: '+str(conflict))
    dest=family_root/FAMILY
    dest_version=dest/VERSION
    if dest_version.exists():raise SystemExit('REFUSED: version exists; preserve previous work: '+str(dest_version))
    prior=dest/'FAMILY.yaml'
    if prior.exists():
        text=prior.read_text(encoding='utf-8')
        if 'catalog_id: A082' not in text or 'slug: quark_substructure_horn_torus' not in text:
            raise SystemExit('REFUSED: family metadata identity mismatch')
    src=Path(__file__).resolve().parent/VERSION
    if not (src/'project.json').is_file():raise SystemExit('REFUSED: missing packaged project.json')
    project=json.loads((src/'project.json').read_text(encoding='utf-8'))
    if project['catalog_id']!='A082' or project['version_id']!='v0.2.0':raise SystemExit('REFUSED: metadata mismatch')
    manifest=json.loads((src/'SOURCE_MANIFEST.json').read_text(encoding='utf-8'))
    for rec in manifest['files']:
        rel=Path(rec['path'])
        if rel.is_absolute() or '..' in rel.parts:raise SystemExit('REFUSED: unsafe inventory path')
        f=src/rel
        if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=rec['sha256']:
            raise SystemExit('REFUSED: SOURCE_MANIFEST_SHA256_MISMATCH: '+str(rel))
    print('SOURCE_VERIFIED',len(manifest['files']))
    print('TARGET',dest_version)
    if args.dry_run:print('DRY_RUN_ONLY: no mutations');return 0
    dest.mkdir(parents=True,exist_ok=True)
    # Copy into a new destination. Never use dirs_exist_ok.
    shutil.copytree(src,dest_version,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache','*-outputs'))
    if not prior.exists():
        shutil.copy2(Path(__file__).resolve().parent/'FAMILY.yaml',prior)
    elif VERSION not in prior.read_text(encoding='utf-8'):
        with prior.open('a',encoding='utf-8') as fd:fd.write('\n  - '+VERSION+'\n')
    print('INSTALLED_NEW_VERSION',dest_version)
    print('ATTENTION: catalog_index.json and family_hierarchy.json are NOT edited by installer; check current registry before admission')
    return 0
if __name__=='__main__':raise SystemExit(main())
