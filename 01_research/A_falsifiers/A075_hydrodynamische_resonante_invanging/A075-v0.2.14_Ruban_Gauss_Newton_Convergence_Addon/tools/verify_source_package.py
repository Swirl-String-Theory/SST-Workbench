"""Fail-closed source package audit: v0.2.14, immutable original baselines."""
from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parents[1]
man=json.loads((root/'SOURCE_FILE_MANIFEST.json').read_text(encoding='utf8'))
if man.get('schema')!='A075-SOURCE-FILES-v0.2.14':
 raise SystemExit('SOURCE_MANIFEST_SCHEMA_MISMATCH')
entries=man.get('entries',[])
if len(entries)<25:raise SystemExit('SOURCE_MANIFEST_INCOMPLETE')
ps=[x['path'] for x in entries]
if len(set(ps))!=len(ps):raise SystemExit('DUPLICATE_SOURCE_PATH')
for e in entries:
 f=(root/e['path']).resolve()
 if not f.is_relative_to(root.resolve()) or not f.is_file():raise SystemExit('SOURCE_MISSING '+e['path'])
 if f.stat().st_size!=e['bytes'] or hashlib.sha256(f.read_bytes()).hexdigest()!=e['sha256']:
  raise SystemExit('SOURCE_MISMATCH '+e['path'])
print('SOURCE_PACKAGE_VERIFIED',len(entries),'files')
