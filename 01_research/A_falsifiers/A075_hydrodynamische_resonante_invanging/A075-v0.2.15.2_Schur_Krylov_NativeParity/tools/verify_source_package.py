"""SHA-256 source-file inventory verification for A075-v0.2.15.2."""
from __future__ import annotations
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1]
MAN=ROOT/'SOURCE_FILE_MANIFEST_v0.2.15.2.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify():
 if not MAN.is_file():raise RuntimeError('A075_V02151_SOURCE_MANIFEST_MISSING')
 d=json.loads(MAN.read_text(encoding='utf8'))
 if d.get('schema')!='A075-SOURCE-FILES-v0.2.15.2':raise RuntimeError('SOURCE_MANIFEST_WRONG_SCHEMA')
 entries=d['entries'];assert len(entries)==d['file_count'] and len(entries)>80
 paths=[x['path'] for x in entries]
 if len(paths)!=len(set(paths)):raise RuntimeError('DUPLICATE_SOURCE_MANIFEST_PATH')
 for item in entries:
  f=(ROOT/item['path']).resolve()
  if not f.is_relative_to(ROOT.resolve()) or not f.is_file():raise RuntimeError('SOURCE_PATH_MISSING_OR_UNSAFE '+item['path'])
  if sha(f)!=item['sha256'] or f.stat().st_size!=item['bytes']:
   raise RuntimeError('SOURCE_TAMPER '+item['path'])
 return len(entries)
if __name__=='__main__':
 try:print('A075-v0.2.15.2 SHA256 SOURCE VERIFIED',verify(),'files');raise SystemExit(0)
 except Exception as exc:print('A075 SOURCE VERIFICATION FAIL:',exc,file=sys.stderr);raise SystemExit(3)
