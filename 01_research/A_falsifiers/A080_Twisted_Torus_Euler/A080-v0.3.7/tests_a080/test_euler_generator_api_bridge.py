"""The original generator source is executed, not only path-detected."""
from pathlib import Path
import json
import pytest
from experiment.euler_generator_bridge import api_smoke,get_source_root
from verify_euler_generator import verify_bundled,verify_manifest,locate

def test_embedded_original_generator_source_hashes():
    x=verify_bundled()
    assert x['status']=='VERIFIED_SUBSET' and x['count']==3

def test_original_generator_function_runs_on_a080_field():
    x=api_smoke(N=16,samples=128,n=-3,dt=.001)
    assert x['status']=='REFERENCE_API_SMOKE_PASS'
    assert x['actual_shared_integrator_invoked'] is True
    assert x['relative_field_step_error']<2e-11
    assert x['divergence_l2']<2e-10
    assert x['tracer_displacement_norm']>0
    assert x['full_cpp_gpu_execution_count']==0

def test_generator_source_manifest_can_be_qualified_without_web(tmp_path):
    p=tmp_path/'EulerTrajectoryResolutionGenerator_v0.4.0'
    p.mkdir()
    (p/'resolver').mkdir()
    content=b'original code test';f=p/'resolver/run.py';f.write_bytes(content)
    import hashlib
    m={'schema':'SOURCE-HASH-2','version':'v0.4.0','entries':{'resolver/run.py':hashlib.sha256(content).hexdigest()}}
    (p/'SOURCE_FILE_MANIFEST.json').write_text(json.dumps(m))
    x=locate(workbench_root=str(tmp_path))
    assert x['status']=='SOURCE_MANIFEST_QUALIFIED' and x['count']==1
    f.write_bytes(b'corrupt')
    x=locate(workbench_root=str(tmp_path))
    assert x['status']=='UNQUALIFIED'

def test_explicit_search_root_ignores_inherited_env(monkeypatch,tmp_path):
    monkeypatch.setenv('SST_EULER_GENERATOR',r'C:\wrong\EulerTrajectoryResolutionGenerator_v0.4.0')
    assert locate(workbench_root=str(tmp_path))['status']=='NOT_FOUND'

def test_reference_not_upgraded_to_a080_full_provider():
    from experiment.euler_generator_bridge import api_smoke
    x=api_smoke()
    assert x['full_solver_uses_generator_for_initial_data'] is False
    assert x['qualification']=='REFERENCE_DIAGNOSTIC_ONLY_NOT_FULL_GENERATOR_CAMPAIGN'
