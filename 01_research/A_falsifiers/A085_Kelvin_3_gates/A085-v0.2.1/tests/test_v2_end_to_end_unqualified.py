"""Synthetic serialized evidence is strictly NEVER certification."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kelvin3g.analyze_v2 import analyze

def test_synthetic_pair_can_compute_but_never_promote(tmp_path):
    n=16;t=np.array([0,.001,.002]);L=8.;y=np.arange(n)*L/n
    u=np.zeros((3,n,n,n,3),dtype='float64')
    for i in range(3):u[i,...,0]=np.sin(2*np.pi*y[None,:,None]/L)
    dirs=[]
    for backend in ('reference','arc'):
        d=tmp_path/backend;d.mkdir();dirs.append(d)
        dtype=np.float64 if backend=='reference' else np.float32
        np.savez_compressed(d/'SNAPSHOTS.npz',velocity=u.astype(dtype),time=t,encounter_count=np.zeros(3,int),box_length=L,cutoff_k=1.4,density=1.)
        md={'actual_backend':'CPU_REFERENCE_NUMPY_FP64' if backend=='reference' else 'INTEL_ARC_XPU_EULER_FP32_TRACER_DD32',
            'provider':'a075','geometry':'ruban','n':n,'box_length':L,'a075_gaussian_core_width':.42,
            't_final':.002,'dt':.001,'seed_sha256':'TEST_SYNTHETIC','steps':2,
            'dataset_sha256':hashlib.sha256((d/'SNAPSHOTS.npz').read_bytes()).hexdigest()}
        (d/'RUN_METADATA.json').write_text(json.dumps(md))
    result=analyze(*dirs,planes=3,theta_points=12)
    assert result['overall_scientific_status']=='UNRESOLVED'
    assert result['K01']['status']=='BLOCKED'
    assert result['K02']['status']=='UNRESOLVED'
    assert result['K03']['status']=='BLOCKED'
    assert result['precision']['full_euler_dd32_verified'] is False
    assert result['parity']['max_relative_l2']<1e-7
