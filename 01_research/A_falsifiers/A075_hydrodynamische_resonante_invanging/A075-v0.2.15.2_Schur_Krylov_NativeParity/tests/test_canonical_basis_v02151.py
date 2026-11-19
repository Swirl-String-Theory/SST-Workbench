import json,hashlib,sys
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from canonical_basis import verify_framework,verify_seed,verify_generator_manifest,status,safe_rel

def test_v112_canonical_freeze_attestation_and_source_hashes():
    f=verify_framework()
    assert f['source_files_verified']==163
    assert f['framework']=='1.1.2-CANONICAL_FROZEN'
    assert f['hardware_executed_by_this_check'] is False

def test_ruban_seed_exact_sha256_and_original_equation():
    assert verify_seed()['seed_sha256']=='127de915c8eaae59325b8bd2697a0ab50c71eb1c5cf0a91fc55ed44de70fcc89'

def test_generator_manifest_pinned_not_synthetic_execution():
    g=verify_generator_manifest()
    assert g['status']=='PINNED_SOURCE_MANIFEST_ONLY' and g['source_file_entries']==208
    assert g['generator_local_runtime']=='NOT_VERIFIED_NOT_EXECUTED'

def test_all_science_backends_fail_closed():
    s=status();lanes=s['validation_lanes']
    assert lanes['lane_1']['cpp_fp64']=='RUN_RECEIPT_REQUIRED'
    assert lanes['lane_2']['intel_arc_dd32']=='RUN_RECEIPT_REQUIRED'
    assert lanes['lane_2']['nvidia_cuda_fp64']=='RUN_RECEIPT_REQUIRED'
    assert s['official_framework_full_certify']=='NOT_EXECUTED_BY_SOURCE_AUDIT'
    assert s['spectrum']=='BLOCKED'

def test_source_path_injection_blocked():
    with pytest.raises(RuntimeError,match='UNSAFE_SOURCE_PATH'):
        safe_rel(ROOT,'../../../../etc/passwd')

def test_cuda_probe_has_no_cpu_fallback(monkeypatch):
    import torch
    from cuda_fp64_parity import cuda_field
    monkeypatch.setattr(torch.cuda,'is_available',lambda:False)
    import numpy as np
    with pytest.raises(RuntimeError,match='CUDA_NOT_AVAILABLE_NO_CPU_FALLBACK'):
        cuda_field(np.zeros((32,3),dtype=np.float64))

def test_project_uses_patch_version():
    obj=json.loads((ROOT/'project.json').read_text(encoding='utf8'))
    assert obj['version']=='v0.2.15.2'
    assert obj['euler_generator'].startswith('EulerTrajectoryResolutionGenerator_v0.4.0')
