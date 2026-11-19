"""Verify the complete source-package SHA256 manifest; no external references or user data."""
from __future__ import annotations
from pathlib import Path
import hashlib,sys
root=Path(__file__).resolve().parent
rows=(root/'MANIFEST.sha256').read_text().splitlines()
seen=set()
for line in rows:
    if '  ' not in line:raise RuntimeError('Malformed checksum row')
    digest,rel=line.split('  ',1)
    if rel in seen or rel.startswith('/') or '..' in Path(rel).parts:raise RuntimeError('Invalid manifest path')
    seen.add(rel)
    p=root/rel
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:
        raise RuntimeError('Source package integrity failure: '+rel)
expected={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p.name!='MANIFEST.sha256'
          and not any(part in ('.pytest_cache','__pycache__') for part in p.relative_to(root).parts)
          and p.suffix.lower() not in ('.pyc','.pyd','.so','.dll','.exe','.obj')}
if seen!=expected:raise RuntimeError('Incomplete source inventory: '+str(sorted(expected.symmetric_difference(seen))))
print('A076-v0.3.0 source manifest PASS:',len(seen),'files')
