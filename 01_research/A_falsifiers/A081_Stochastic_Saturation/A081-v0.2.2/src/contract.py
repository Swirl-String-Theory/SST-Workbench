"""Fail-closed pinned integrations for Euler Trajectory Generator v0.4.0 / Framework v1.1.2.
No source is embedded or copied from the user's external working tree.
"""
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
PINS=json.loads((BASE/'configs'/'PROVENANCE_PINS.json').read_text(encoding='utf-8'))

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def checked_sources(generator,a075):
    g=Path(generator).expanduser().resolve();a=Path(a075).expanduser().resolve()
    record={'generator_root':str(g),'a075_root':str(a),'generator':{},'a075':{},'ruban_seed':None,'framework':None}
    for folder,mapping,key in [(g,PINS['generator_files_sha256'],'generator'),(a,PINS['a075_source_pins'],'a075')]:
        for rel,want in mapping.items():
            path=folder/rel
            if not path.is_file():raise FileNotFoundError('MISSING_PINNED_SOURCE: '+str(path))
            actual=sha(path)
            if actual!=want:raise RuntimeError('PINNED_SOURCE_DRIFT: '+str(path)+' actual='+actual+' expected='+want)
            record[key][rel]=actual
    # Framework source identity must be established via generator's own exact 163-file verifier.
    # No unrelated site-package / Path fallback can provide a substitute.
    sys.path.insert(0,str(g)) if str(g) not in sys.path else None
    from framework_bootstrap import resolve_framework_root
    framework=resolve_framework_root()
    record['framework']={'root':str(framework),'verified_files':163,'version':'1.1.2',
                         'package_manifest_sha256':sha(framework/'PACKAGE_MANIFEST.json')}
    # The seed is discovered using the pinned A075 Ruban module rather than a guessed file name.
    import importlib
    if str(a) not in sys.path:sys.path.insert(0,str(a))
    mod=importlib.import_module('experiment.ruban')
    if not Path(mod.__file__).resolve().is_relative_to(a):
        raise RuntimeError('NONLOCAL_RUBAN_SEED_IMPORT')
    primary=getattr(mod,'PRIMARY',None)
    if not isinstance(primary,str):raise RuntimeError('RUBAN_PRIMARY_UNAVAILABLE')
    seed=a/'inputs'/'ruban_t23'/primary
    if not seed.is_file():raise FileNotFoundError('RUBAN_PRIMARY_SEED_MISSING '+str(seed))
    import numpy as np
    pts,provenance=mod.load_primary_seed(seed)
    pts=np.asarray(pts)
    if pts.ndim!=2 or pts.shape[1]!=3 or len(pts)<16 or not np.isfinite(pts).all():raise ValueError('INVALID_RUBAN_SEED')
    record['ruban_seed']={'path':str(seed),'sha256':sha(seed),'points':len(pts),'source_metadata':str(provenance)[:2500]}
    return record

def framework_parity(candidate,reference,tolerance,framework_root):
    root=str(Path(framework_root).resolve())
    if root not in sys.path:sys.path.insert(0,root)
    from sst_falsifier import backend_contract
    if not Path(backend_contract.__file__).resolve().is_relative_to(Path(root)):
        raise RuntimeError('WRONG_FRAMEWORK_PARITY_MODULE')
    return backend_contract.parity_gate(candidate,reference,tolerance)
