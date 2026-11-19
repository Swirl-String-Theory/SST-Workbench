"""Read-only SHA-256 manifest verification of the v0.2.15 source distribution."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
MAN=ROOT/'SOURCE_FILE_MANIFEST_v0.2.15.json'
if not MAN.is_file():raise SystemExit('SOURCE_MANIFEST_MISSING')
d=json.loads(MAN.read_text(encoding='utf8'))
if d.get('schema')!='A075-SOURCE-FILES-v0.2.15':raise SystemExit('WRONG_SOURCE_MANIFEST_SCHEMA')
items=d['entries']
if len(items)<50 or len({x['path'] for x in items})!=len(items):raise SystemExit('SOURCE_MANIFEST_INCOMPLETE_OR_DUPLICATE')
for item in items:
 p=(ROOT/item['path']).resolve()
 if not p.is_relative_to(ROOT.resolve()) or not p.is_file():raise SystemExit('SOURCE_MISSING '+item['path'])
 if p.stat().st_size!=item['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:
  raise SystemExit('SOURCE_TAMPER '+item['path'])
print('A075-v0.2.15 SOURCE PACKAGE VERIFIED:',len(items),'files')
