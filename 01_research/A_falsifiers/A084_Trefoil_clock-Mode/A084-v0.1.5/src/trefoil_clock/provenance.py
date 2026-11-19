"""Fail-closed verification against archived genuine v0.4.0 source manifest and A075 pins."""
from __future__ import annotations
import hashlib,json,os
from pathlib import Path
A075_PINS={
'experiment/euler3d.py':'e66cb8430d70e2738f6ddb2505d446c47b2a11cb71d9f6310ebbb2321748a063',
'experiment/ruban.py':'6c402e8f9928556f3593447ef85f7874d23f472f21d689261a30bafa623642f6'}
def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
def inspect_upstream(manifest_path,upstream_root=None,a075_root=None,required=False):
    root=Path(upstream_root or os.environ.get('SST_EULER_GENERATOR_ROOT','')).expanduser() if (upstream_root or os.environ.get('SST_EULER_GENERATOR_ROOT')) else None
    a075=Path(a075_root or os.environ.get('SST_A075_SOURCE_ROOT','')).expanduser() if (a075_root or os.environ.get('SST_A075_SOURCE_ROOT')) else None
    result={'upstream_verified':False,'a075_verified':False,'framework_version':'1.1.2',
            'generator_version':'v0.4.0','manifest_sha256':sha(manifest_path),
            'upstream_root':str(root) if root else None,'a075_root':str(a075) if a075 else None,
            'status':'NOT_VERIFIED','missing':[],'mismatch':[]}
    if root:
        m=json.loads(Path(manifest_path).read_text(encoding='utf-8'))
        if m.get('version')!='v0.4.0':raise RuntimeError('MANIFEST_NOT_V0.4.0')
        for rel,want in m['entries'].items():
            p=root/rel
            if not p.is_file():result['missing'].append(rel)
            elif sha(p)!=want:result['mismatch'].append(rel)
        result['upstream_verified']=not result['missing'] and not result['mismatch']
    if a075:
        for rel,want in A075_PINS.items():
            p=a075/rel
            if not p.is_file():result['missing'].append('A075/'+rel)
            elif sha(p)!=want:result['mismatch'].append('A075/'+rel)
        result['a075_verified']=all((a075/p).is_file() and sha(a075/p)==h for p,h in A075_PINS.items())
        primary=list((a075/'inputs'/'ruban_t23').glob('*.npz')) if (a075/'inputs'/'ruban_t23').exists() else []
        result['a075_primary_seed_candidates']=[{'path':str(p),'sha256':sha(p)} for p in primary]
    result['status']='VERIFIED' if result['upstream_verified'] and result['a075_verified'] else 'NOT_VERIFIED'
    if required and result['status']!='VERIFIED':
        raise RuntimeError('REQUIRED_SOURCES_NOT_VERIFIED: '+json.dumps({k:result[k] for k in ('missing','mismatch','status')}))
    return result
