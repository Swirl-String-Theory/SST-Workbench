"""Packaging regression: the exact embedded Framework inventory must be present."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def test_embedded_runtime_inventory_complete():
    runtime=ROOT/'_sst_runtime'
    manifest=json.loads((runtime/'RUNTIME_SNAPSHOT_MANIFEST.json').read_text())
    assert manifest['version']=='1.1.2'
    assert len(manifest['files'])==165
    for entry in manifest['files']:
        p=runtime/entry['path']
        assert p.is_file(),str(p)
        assert hashlib.sha256(p.read_bytes()).hexdigest()==entry['sha256'],str(p)

def test_windows_installer_and_requirements_present():
    assert (ROOT/'requirements.txt').is_file()
    for name in ('install_requirements.cmd','run_a083_reference.cmd',
                'run_a083_cpp_reference.cmd','run_a083_visualizer.cmd'):
        assert (ROOT/name).is_file(),name
    assert (ROOT/'project.json').read_text().find('v0.3.1')!=-1

def test_source_of_private_template_is_generic():
    runtime=ROOT/'_sst_runtime'/'instance_template'/'private'
    assert (runtime/'README_PRIVATE.md').is_file()
    assert not (runtime/'OPAQUE_ID_KEY.bin').exists()
    assert not (runtime/'REVEAL_NONCE.bin').exists()
