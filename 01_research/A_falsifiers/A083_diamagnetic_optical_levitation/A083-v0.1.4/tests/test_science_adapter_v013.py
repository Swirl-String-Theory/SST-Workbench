from pathlib import Path
import hashlib,json
import numpy as np
from experiment.backend_matrix import _inputs,run_backend_matrix
from experiment.magnetostatics import field_numpy

def test_common_hashed_50_query_inputs():
    root=Path(__file__).resolve().parents[1]
    m,src,pts,d=_inputs(root)
    assert src.shape==(2048,4)
    assert pts.shape==(50,3)
    assert len(d)==64
    assert np.isfinite(src).all()
    assert np.isfinite(field_numpy(pts,m,16)).all()

def test_absent_hardware_does_not_count(tmp_path):
    root=Path(__file__).resolve().parents[1]
    data=run_backend_matrix(root=root,cfg={'gpu':{'provider':'intel','precision':'dd32'}},mode='FULL',
           output_dir=tmp_path,devices={'py':{'available':True},'cpp':{'available':False},'gpu':{'available':False}})
    assert data['py']['executed'] is True
    assert data['gpu']['executed'] is False
    assert data['cpp']['executed'] is False
    assert (tmp_path/'py.json').is_file()
    assert not (tmp_path/'gpu.json').exists()

def test_native_worker_command_preserves_framework_probe():
    root=Path(__file__).resolve().parents[1]
    src=(root/'native/cpp/sycl_worker.cpp').read_text()
    assert 'CMD_MAG_DD32=10' in src
    assert 'a083_magnet_dd32' in src
    assert 'ds_mul' in src and 'ds_add' in src and 'ds_sqrt' in src
    assert '--probe' in src and 'CMD_DD32' in src
