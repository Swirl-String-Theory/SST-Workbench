"""A083-v0.3.0 thermal science matrix and hardware gate safety tests."""
from pathlib import Path
import numpy as np
from experiment.backend_matrix import _science_inputs,run_backend_matrix,reference_matrix,normalized
ROOT=Path(__file__).resolve().parents[1]

def test_preregistered_hashed_transient_inputs():
    m,g,c,mech,inp,d=_science_inputs(ROOT)
    assert inp['grid_n']==11 and inp['steps']==1600
    assert inp['sensitivity'].shape==(121,6)
    assert inp['K'].shape==(6,6)
    assert len(d)==64
    assert np.isfinite(mech['K']).all()

def test_reference_observable_has_532_finite_values():
    m,g,c,mech,inp,d=_science_inputs(ROOT)
    o=normalized(reference_matrix(m,g,c,mech),11)
    assert o.shape==(532,) and np.isfinite(o).all()

def test_missing_gpu_no_execution_claim(tmp_path):
    out=run_backend_matrix(root=ROOT,cfg={'gpu':{'provider':'intel','precision':'dd32'}},mode='FULL',
        output_dir=tmp_path,devices={'py':{'available':True},'cpp':{'available':False},'gpu':{'available':False}})
    assert out['py']['executed'] is True
    assert out['cpp']['executed'] is False
    assert out['gpu']['executed'] is False
    assert (tmp_path/'py.json').exists()
    assert not (tmp_path/'gpu.json').exists()

def test_native_gpu_command_is_thermodynamic_not_field_only():
    src=(ROOT/'native/cpp/sycl_worker.cpp').read_text()
    assert 'CMD_THERMAL_DD32=11' in src and 'a083_thermal_dd32' in src
    assert 'sycl::local_accessor' in src and 'item.barrier' in src
