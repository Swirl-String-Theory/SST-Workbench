"""Real C++ scientific parity; never use Python fallback for missing native module."""
import json
from pathlib import Path
import numpy as np
import pytest
from experiment.euler_twist import execute as execute_python
from experiment.euler_cpp import execute as execute_cpp


def get_cpp():
    try:
        from native_ext import _sst_native
    except ImportError:
        pytest.skip('native_cpp_not_built; BACKEND_PREFLIGHT needed')
    if not hasattr(_sst_native,'euler_twist_simulate'):
        pytest.fail('CPP module exists but native Euler science entrypoint missing')
    return _sst_native


def config():
    conf=json.loads((Path(__file__).parents[1]/'configs/smoke.json').read_text())
    conf['n_values']=[-3,-2,-1,0,1,2,3]
    return conf


def test_cpp_is_actual_native_science():
    mod=get_cpp()
    assert mod.backend_info()['precision']=='float64'
    native=execute_cpp(config())
    assert native['backend']=='native-cpp17-fp64-radix2-fft'
    assert len(native['results'])==7
    assert native['scientific_status']=='UNRESOLVED_DIAGNOSTIC_ONLY'
    assert [c['n'] for c in native['results']]==list(range(-3,4))
    for row in native['results']:
        assert np.isfinite(row['fit']['sigma'])
        assert row['invariants_initial']['divergence_l2']<1e-10
        assert abs(row['energy_drift_relative'])<1e-6


def test_cpp_python_same_full_euler_model():
    get_cpp()
    cfg=config()
    native=execute_cpp(cfg)
    py=execute_python(cfg)
    for a,b in zip(native['results'],py['results']):
        assert a['n']==b['n']
        assert np.isclose(a['invariants_initial']['kinetic_energy'],b['invariants_initial']['kinetic_energy'],rtol=1e-11,atol=1e-12)
        assert np.isclose(a['invariants_initial']['helicity'],b['invariants_initial']['helicity'],rtol=1e-10,atol=1e-12)
        assert abs(a['fit']['sigma']-b['fit']['sigma'])<1e-8
        assert np.allclose(a['distance'],b['distance'],rtol=1e-9,atol=1e-12)


def test_cpp_requires_power_of_two():
    get_cpp()
    cfg=config();cfg['N']=24
    with pytest.raises(RuntimeError,match='power of 2|power of two'):
        execute_cpp(cfg)


def test_cpp_preserves_complete_twist_case_receipts(tmp_path):
    get_cpp()
    out=tmp_path/'cases'
    execute_cpp(config(),case_dir=out)
    receipts=sorted(out.glob('n_*.json'))
    assert len(receipts)==7
    assert {json.loads(p.read_text())['case']['n'] for p in receipts}==set(range(-3,4))
    assert all(json.loads(p.read_text())['scientific_status']=='UNRESOLVED_DIAGNOSTIC_ONLY' for p in receipts)
