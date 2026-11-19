#!/usr/bin/env python3
"""Offline stdlib verification: no Drive, Workbench or external framework required."""
from pathlib import Path
import hashlib, json, sys
root=Path(__file__).resolve().parent
m=json.loads((root/'_sst_runtime'/'RUNTIME_SNAPSHOT_MANIFEST.json').read_text('utf-8'))
errors=[]
for e in m['files']:
    p=root/'_sst_runtime'/e['path']
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=e['sha256']:
        errors.append(e['path'])
if len(m['files'])!=m['file_count']:errors.append('manifest count mismatch')
source=json.loads((root/'SOURCE_BUNDLE_MANIFEST.json').read_text('utf-8'))
for e in source['files']:
    p=root/e['path']
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=e['sha256']:
        errors.append(e['path'])
print(json.dumps({'runtime_verified':len(m['files']),'source_files_verified':len(source['files']),'errors':errors,'status':'PASS' if not errors else 'FAIL'},indent=2))
sys.exit(0 if not errors else 3)
