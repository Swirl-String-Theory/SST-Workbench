"""Verify GPU mathematical operator locally, and fail closed with no accelerator."""
import pytest
import torch
from experiment.euler_gpu import TorchEuler,cpu_operator_diagnostic,require_gpu

def test_gpu_operator_cpu_math_only_not_execution():
    d=cpu_operator_diagnostic(8)
    assert d['device']=='cpu'
    assert d['scientific_execution'] is False
    assert d['max_divergence_fourier']<1.e-12
    assert d['energy']>0

def test_missing_gpu_providers_fail_closed(monkeypatch):
    monkeypatch.setattr(torch.cuda,'is_available',lambda: False)
    with pytest.raises(RuntimeError,match='no CPU fallback'):
        require_gpu('cuda')
    if hasattr(torch,'xpu'):
        monkeypatch.setattr(torch.xpu,'is_available',lambda: False)
        with pytest.raises(RuntimeError,match='no CPU fallback'):
            require_gpu('intel')

def test_pseudo_spectral_euler_rhs_respects_projection():
    t=torch; s=TorchEuler(8,5.,t,t.device('cpu'),dtype=t.float64)
    u=t.randn((3,8,8,8),dtype=t.float64)*0.01
    rhs=s.rhs(s.proj(s.fft(u)))
    kdot=t.sum(s.K*rhs,dim=0)
    assert float(t.max(t.abs(kdot)).item())<1.e-12

def test_gpu_config_explicit_fp32():
    from pathlib import Path
    s=(Path(__file__).resolve().parents[1]/'falsifier.toml').read_text()
    assert 'precision = "float32"' in s
    assert 'profile = "gpu"' in s


def test_torch_spectral_operator_matches_numpy_cpu_fp64():
    """Independent CPU-only mathematical test; no GPU execution is asserted."""
    import numpy as np
    from experiment.euler_twist import EulerFFT
    rng=np.random.default_rng(20261030)
    v=rng.normal(size=(16,16,16,3))*0.01
    np_solver=EulerFFT(16,5.0)
    tv=torch.from_numpy(np.moveaxis(v,-1,0).copy())
    ts=TorchEuler(16,5.0,torch,torch.device('cpu'),dtype=torch.float64)
    nh=np_solver.project_hat(np_solver.fft(v))
    th=ts.proj(ts.fft(tv))
    assert np.allclose(nh,np.moveaxis(th.numpy(),0,-1),rtol=1e-12,atol=1e-12)
    np_rhs=np_solver.rhs(nh)
    t_rhs=ts.rhs(th)
    assert np.allclose(np_rhs,np.moveaxis(t_rhs.numpy(),0,-1),rtol=1e-12,atol=1e-12)
