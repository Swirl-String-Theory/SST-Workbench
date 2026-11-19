"""Regression for the real v0.3.10 KeyError before native GPU execution."""
import json,subprocess,sys
import numpy as np
import pytest
from run_native_sycl_dd32 import ROOT,parse,check,initial

def test_original_full_protocol_defaults_k1_no_keyerror():
    cfg=json.loads((ROOT/'configs/full_protocol.json').read_text('utf-8'))
    cfg.pop('perturbation_mode',None)  # reproduce exact v0.3.10 original source config
    cfg.update(N=16,box=5.0,core=0.25,samples=256,epsilon=1e-4)
    arrays,geometry=initial(cfg)
    assert arrays.dtype==np.dtype('<f8')
    assert arrays.size==9*16**3 and np.isfinite(arrays).all()
    assert geometry['core_cells']==pytest.approx(0.8)

def test_cli_mode_default_and_explicit_modes_are_distinct():
    default=parse([])
    assert default.perturbation_mode=='k1'
    assert parse(['--perturbation-mode','k2']).perturbation_mode=='k2'
    assert check(default)==[0,2]
    cfg=json.loads((ROOT/'configs/full_protocol.json').read_text('utf-8'))
    cfg.update(N=16,box=5.0,core=0.25,samples=256,epsilon=1e-4)
    cfg['perturbation_mode']='k1';a,_=initial(cfg)
    cfg['perturbation_mode']='k2';b,_=initial(cfg)
    assert not np.array_equal(a,b)

def test_input_only_cli_runs_without_native_binary_and_no_science():
    proc=subprocess.run([sys.executable,str(ROOT/'run_native_sycl_dd32.py'),
        '--check-input-only','--N','16','--box','5','--core','0.25','--samples','256'],
        cwd=str(ROOT),capture_output=True,text=True,timeout=90)
    assert proc.returncode==0,proc.stderr
    receipt=json.loads(proc.stdout)
    assert receipt['status']=='INPUT_CONTRACT_PASS_NO_GPU_SCIENCE'
    assert receipt['perturbation_mode']=='k1' and receipt['science_executed'] is False
    assert len(receipt['input_sha256'])==64
    assert receipt['input_fields']==9

def test_source_and_binary_dd32_kernel_unchanged():
    import hashlib, zipfile
    # Original source from the immediately preceding release is cryptographically pinned.
    assert hashlib.sha256((ROOT/'historical_source/native_sycl_v0313.cpp').read_bytes()).hexdigest()=='9d03fc7a8d41ed77bd7553642bb339dddb1e88bce05291777d8716191b5bbfd4'
    # v0.3.14 intentionally adds snapshot readback/timing hooks to its native source.
    current=(ROOT/'native/sycl/a080_native_dd32_euler.cpp').read_text()
    previous=(ROOT/'historical_source/native_sycl_v0313.cpp').read_text()
    for start,end in [(' void fft3(', ' void project('),(' void project(', ' void curl('),
                      (' void curl(', ' void crossreal('),(' void crossreal(', ' void sum2('),
                      (' void sum2(', ' double distance('),(' double distance(', ' struct Stats{')]:
        assert current[current.index(start):current.index(end)]==previous[previous.index(start):previous.index(end)]
    assert hashlib.sha256((ROOT/'native/sycl/dd32_math.hpp').read_bytes()).hexdigest()=='f7dcc99cd289e3d396e8a50510f9dad370a4bab5479e554d53a74e191e7cc2bf'
