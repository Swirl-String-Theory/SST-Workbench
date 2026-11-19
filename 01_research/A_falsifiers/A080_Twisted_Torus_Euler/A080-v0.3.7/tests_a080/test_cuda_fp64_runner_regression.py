"""v0.3.6: CPU mathematical regression for CUDA FP64 kernel code path.

This does NOT attest actual CUDA execution, device identity or GTX1060 support.
"""
from __future__ import annotations
import math
import torch
import pytest
from experiment.euler_gpu import TorchEuler, run_case
from experiment.gpu_precision_lanes import initial_components, _run_case_cuda


@pytest.mark.parametrize("n",[0,2])
def test_cuda_fp64_euler_case_math_on_cpu(n):
    torch.set_num_threads(min(torch.get_num_threads(),2))
    cfg=dict(N=16,box=5.0,p=2,q=3,b=0.154,core=0.25,samples=96,
             epsilon=1e-4,perturbation_mode='k1',t_end=0.035,
             dt_max=0.0035,cfl=0.12,steps_cap=100)
    dev=torch.device('cpu')
    s=TorchEuler(16,5.0,torch,dev,dtype=torch.float64)
    a,b,k,geometry=initial_components(cfg,torch,dev,torch.float64)
    base=[a[j]+float(n)*b[j] for j in range(3)]
    # Check that the research-lane wrapper and baseline Euler pipeline do the
    # same on the same input tensors and timesteps, without GPU emulation claims.
    with torch.no_grad():
        actual=_run_case_cuda(s,base,k,n,cfg)
        expected=run_case(s,torch.stack(base,dim=0),torch.stack(k,dim=0),n,cfg)
    assert actual['steps']==expected['steps']>=5
    assert actual['t_end']==pytest.approx(0.035,abs=1e-13)
    assert actual['distance']==pytest.approx(expected['distance'],rel=1e-11,abs=1e-13)
    assert math.isfinite(actual['energy_drift_relative'])
    assert math.isfinite(actual['helicity_drift_relative'])
    assert actual['fit']['sigma']==pytest.approx(expected['fit']['sigma'],rel=1e-8,abs=1e-10)
