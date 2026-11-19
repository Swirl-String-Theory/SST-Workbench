"""Mathematical reference tests: never call CPU diagnostics GPU hardware evidence."""
import numpy as np
import pytest
import torch
from experiment.dd32_torch import DS,CDS,DD32FFT,DD32Euler
from experiment.euler_gpu import TorchEuler
from experiment.gpu_precision_lanes import execute_precision_lane

def _read(x):return x.h.double()+x.l.double()

def test_dd32_complex_fft_roundtrip_and_reference_cpu():
    rng=np.random.default_rng(20261106);x=rng.normal(size=(8,8,8))
    a=DS.make(torch.from_numpy(x),torch,torch.device('cpu'))
    f=DD32FFT(torch,torch.device('cpu'))
    ah=f.fftn(CDS.real(a));ref=np.fft.fftn(x)
    measured=(_read(ah.r)+1j*_read(ah.i)).numpy()
    assert np.max(np.abs(measured-ref)) < 1e-10
    back=f.fftn(ah,inverse=True)
    assert np.max(np.abs(_read(back.r).numpy()-x)) < 1e-11

def test_dd32_arithmetic_retains_small_increment_cpu():
    a=DS.make(1.,torch,torch.device('cpu'))
    b=DS.make(1e-9,torch,torch.device('cpu'))
    z=(a+b)-a
    assert abs(z.item_double()-1e-9)<1e-14
    z=(a+b)*DS.make(1.01,torch,torch.device('cpu'))
    assert abs(z.item_double()-(1+1e-9)*1.01)<2e-13

def test_dd32_euler_one_step_matches_fp64_cpu():
    rng=np.random.default_rng(23);N=8;box=4.0
    v=rng.normal(size=(3,N,N,N))*0.005
    sd=DD32Euler(N,box,torch,torch.device('cpu'))
    start=sd.real_to_fourier([DS.make(torch.from_numpy(v[j]),torch,torch.device('cpu')) for j in range(3)])
    nextdd=sd.step(start,0.001)
    ref=TorchEuler(N,box,torch,torch.device('cpu'),dtype=torch.float64)
    nextref=ref.step(ref.proj(ref.fft(torch.from_numpy(v))),0.001)
    measured=np.stack([(_read(z.r)+1j*_read(z.i)).numpy() for z in nextdd])
    err=np.max(np.abs(measured-nextref.numpy()))
    assert err<1e-9
    assert sd.stats(nextdd)['divergence_l2']<1e-10

def test_nonexistent_hardware_is_not_claimed(monkeypatch):
    monkeypatch.setattr(torch.cuda,'is_available',lambda:False)
    with pytest.raises(RuntimeError,match='no CPU fallback'):
        execute_precision_lane({'N':16},'cuda','float64')
    if hasattr(torch,'xpu'):
        monkeypatch.setattr(torch.xpu,'is_available',lambda:False)
        with pytest.raises(RuntimeError,match='no CPU fallback'):
            execute_precision_lane({'N':16},'intel','dd32')

def test_framework_runtime_source_and_precision_separation():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    native=(root/'_sst_runtime'/'sst_falsifier'/'auto_backend_matrix.py').read_text()
    assert 'cuda-native-fp64' in native and 'sycl-native-dd32' in native
    gpu=(root/'experiment'/'gpu_precision_lanes.py').read_text()
    assert "'authoritative_framework_native_worker':False" in gpu
    assert "'framework_execution_contract':'SEPARATE_SCIENCE_LANE_NOT_NATIVE_WORKER_ATTESTED'" in gpu
    cmds=(root/'run_gpu_cuda_fp64.cmd').read_text()
    assert '--provider cuda --precision float64' in cmds

def test_dd32_full_euler_step_n16_against_fp64_cpu():
    rng=np.random.default_rng(2026)
    N=16;box=5.;v=rng.normal(size=(3,N,N,N))*0.002
    sd=DD32Euler(N,box,torch,torch.device('cpu'))
    start=sd.real_to_fourier([DS.make(torch.from_numpy(v[j]),torch,torch.device('cpu')) for j in range(3)])
    observed=sd.step(start,0.0001)
    reference=TorchEuler(N,box,torch,torch.device('cpu'),dtype=torch.float64)
    expected=reference.step(reference.proj(reference.fft(torch.from_numpy(v))),0.0001)
    obs=np.stack([(_read(x.r)+1j*_read(x.i)).numpy() for x in observed])
    rel=np.linalg.norm(obs-expected.numpy())/np.linalg.norm(expected.numpy())
    assert rel < 1e-11
