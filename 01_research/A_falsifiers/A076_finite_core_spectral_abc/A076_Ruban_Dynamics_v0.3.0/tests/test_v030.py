"""A076-v0.3.0 independent regression tests; a local CPU test is NOT hardware GPU validation."""
from pathlib import Path
import hashlib,json,shutil
import numpy as np
import pytest
from experiment.dynamics_engine import (load_seed,decimate,velocity_np,evolve_np,spatial_temporal_diagnostics,
    rigid_aligned_distance,perturb,GAMMA,DELTA,LAMBDA,SEED_SHA,PRIOR_SHA)
from experiment.prior_audit import inspect_prior

SOURCE=Path(__file__).resolve().parents[1]

def _fixture(tmp_path):
    d=tmp_path/'input';d.mkdir()
    for src,dst in [
       ('user_ruban_B0154_paper.xyz','A007_T23_B0154_PAPER_ORIENTATION_N1024.xyz'),
       ('upstream_geometry_manifest.json','A007_UPSTREAM_GEOMETRY_MANIFEST.json'),
       ('PRIOR_A076_v0.2.0_FULL_BLIND.zip','A076_v0.2.0_FULL_BLIND.zip')]:
        shutil.copy2(SOURCE/src,d/dst)
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    (d/'DYNAMICS_INPUT_PIN.json').write_text(json.dumps({
      'source_sha256':sha(d/'A007_T23_B0154_PAPER_ORIENTATION_N1024.xyz'),
      'upstream_manifest_sha256':sha(d/'A007_UPSTREAM_GEOMETRY_MANIFEST.json')}))
    return tmp_path

def test_prior_full_A_false_positive_detected(tmp_path):
    root=_fixture(tmp_path);a=inspect_prior(root)
    assert a['original_classification']['A']=='A_SUPPORTED_WITHIN_GRID_SCOPE'
    assert a['corrected_A']=='UNRESOLVED' and a['corrected_B']=='UNRESOLVED'
    assert len(a['raw_m2_growth_events']['160'])>=1
    assert len(a['raw_m2_growth_events']['192'])>=1
    assert a['retraction']['incorrect_A_positive']

def test_seed_hash_and_ratio(tmp_path):
    root=_fixture(tmp_path);p,meta=load_seed(root)
    assert p.shape==(1024,3) and meta['seed_sha256']==SEED_SHA
    r=np.hypot(p[:,0],p[:,1]);b=np.sqrt((r-1)**2+p[:,2]**2)
    assert np.max(np.abs(b-.154))<1e-9
    assert decimate(p,128).shape==(128,3)

def test_source_tamper_rejected(tmp_path):
    root=_fixture(tmp_path);f=root/'input'/'A007_T23_B0154_PAPER_ORIENTATION_N1024.xyz'
    f.write_bytes(f.read_bytes()+b'\n')
    with pytest.raises(RuntimeError,match='HASH MISMATCH'):load_seed(root)

def test_fixed_final_time_and_finiteness(tmp_path):
    p,_=load_seed(_fixture(tmp_path));p=decimate(p,64)
    u=velocity_np(p); assert u.shape==p.shape and np.isfinite(u).all()
    out=evolve_np(p,.002,.0005)
    assert np.isfinite(out).all() and rigid_aligned_distance(p,out)>0
    with pytest.raises(ValueError,match='final time'):evolve_np(p,.0023,.0005)

def test_full_ladders_and_perturbations(tmp_path):
    root=_fixture(tmp_path);d=spatial_temporal_diagnostics(root,'FULL')
    assert len(d['spatial'])==4 and len(d['temporal'])==3
    assert d['spatial_monotone'] and d['temporal_monotone']
    assert d['spatial_asymptotic'] is False
    assert len(d['perturbations'])==3
    assert d['physics_stability']=='UNRESOLVED'

def test_rigid_invariance():
    p=np.arange(36,dtype=float).reshape(12,3);p[:,0]+=np.sin(np.arange(12))
    th=.3;R=np.array([[np.cos(th),-np.sin(th),0],[np.sin(th),np.cos(th),0],[0,0,1]])
    assert rigid_aligned_distance(p,p@R+np.array([1,2,3]))<1e-12

def test_torch_cpu_rhs_formula_only(tmp_path):
    # This is explicitly a CPU algebra comparison. Never count as Intel/CUDA GPU execution.
    torch=pytest.importorskip('torch')
    from experiment.dynamics_engine import velocity_gpu_torch
    p,_=load_seed(_fixture(tmp_path));p=decimate(p,64)
    v0=velocity_np(p)
    v1=velocity_gpu_torch(torch.tensor(p,dtype=torch.float32),DELTA,LAMBDA,GAMMA).numpy()
    assert np.linalg.norm(v0-v1)/np.linalg.norm(v0)<2e-5
