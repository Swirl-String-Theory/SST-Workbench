"""Standalone framework snapshot contract tests."""
from pathlib import Path
import hashlib, json
import pytest

ROOT=Path(__file__).resolve().parents[1]

def test_embedded_runtime_manifest_exact():
    mf=json.loads((ROOT/'_sst_runtime'/'RUNTIME_SNAPSHOT_MANIFEST.json').read_text('utf-8'))
    assert mf['version']=='1.1.2'
    assert mf['file_count']==len(mf['files'])
    for entry in mf['files']:
        path=ROOT/'_sst_runtime'/entry['path']
        assert path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest()==entry['sha256']

def test_framework_load_is_embedded():
    from framework_bootstrap import load_framework
    resolved=load_framework()
    assert resolved==(ROOT/'_sst_runtime').resolve()
    import sst_falsifier
    assert (ROOT/'_sst_runtime') in Path(sst_falsifier.__file__).resolve().parents

def test_no_workbench_framework_dependency():
    from framework_bootstrap import resolve_framework_root
    assert resolve_framework_root()==(ROOT/'_sst_runtime').resolve()
    assert not (ROOT/'.sst_framework_root').exists()

def test_source_contract_embedded():
    s=json.loads((ROOT/'source_contract.json').read_text('utf-8'))
    assert s['allow_no_external_sources'] is True
    assert s['sources']==[]
    assert (ROOT/s['embedded_sources'][0]['relative_to_instance']).exists()
