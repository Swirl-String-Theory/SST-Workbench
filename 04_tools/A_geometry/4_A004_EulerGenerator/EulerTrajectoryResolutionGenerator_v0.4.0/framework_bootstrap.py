"""Immutable 1.1.2 framework bridge. No environment fallback or modified framework source."""
from pathlib import Path
import hashlib,importlib,json,sys
ROOT=Path(__file__).resolve().parent
RUNTIME=ROOT/'_sst_runtime'
class FrameworkBootstrapError(RuntimeError):pass

def resolve_framework_root():
    frozen=json.loads((ROOT/'FRAMEWORK_CANONICAL_FREEZE.json').read_text())
    if frozen.get('status')!='CANONICAL_FROZEN' or frozen.get('version')!='1.1.2':raise FrameworkBootstrapError('INVALID_CANONICAL_FREEZE_ATTESTATION')
    data=(RUNTIME/'PACKAGE_MANIFEST.json').read_bytes()
    if hashlib.sha256(data).hexdigest()!=frozen['package_manifest_sha256']:raise FrameworkBootstrapError('PACKAGE_MANIFEST_MISMATCH')
    manifest=json.loads(data)
    if len(manifest['files'])!=frozen['source_files_verified'] or len(manifest['files'])!=163:raise FrameworkBootstrapError('RUNTIME_FILE_COUNT_MISMATCH')
    for item in manifest['files']:
        rel=Path(item['path']);src=RUNTIME/rel
        if rel.is_absolute() or '..' in rel.parts or not src.is_file():raise FrameworkBootstrapError('INVALID_RUNTIME_PATH '+str(rel))
        if src.stat().st_size!=item['size'] or hashlib.sha256(src.read_bytes()).hexdigest()!=item['sha256']:
            raise FrameworkBootstrapError('RUNTIME_SOURCE_CHANGED '+str(rel))
    return RUNTIME.resolve()

def load_framework():
    root=resolve_framework_root();sys.path.insert(0,str(root))
    for name in list(sys.modules):
        if name=='sst_falsifier' or name.startswith('sst_falsifier.'):del sys.modules[name]
    importlib.invalidate_caches()
    mod=importlib.import_module('sst_falsifier')
    if Path(mod.__file__).resolve().parent.parent!=root:raise FrameworkBootstrapError('NONLOCAL_FRAMEWORK_IMPORT')
    return root
