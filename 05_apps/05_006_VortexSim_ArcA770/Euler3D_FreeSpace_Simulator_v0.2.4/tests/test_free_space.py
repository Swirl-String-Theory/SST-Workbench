import numpy as np
import pytest
from free_euler.geometry import ring
from free_euler.free_space import FreeSpaceNumPy,gaussian_vorticity,div
from free_euler.provenance import preflight


def test_free_space_discrete_divergence():
    s=FreeSpaceNumPy(n=16,box=6)
    w=gaussian_vorticity([ring(n=96)],n=16,box=6,sigma=.4,max_samples=96)
    s.set_omega(w)
    d=s.diagnostics()
    assert d['div_u_max']<1e-12
    assert d['div_omega_max']<1e-12
    assert d['initial_solenoidal_reconstruction_change']>0.


def test_small_unforced_euler_step_energy():
    s=FreeSpaceNumPy(n=16,box=6)
    s.set_omega(gaussian_vorticity([ring(n=96)],n=16,box=6,sigma=.4,max_samples=96))
    a=s.diagnostics();s.step(.002);b=s.diagnostics()
    assert b['time']==.002
    assert np.isfinite(b['energy_omega_dot_A'])
    assert abs(a['energy_omega_dot_A']-b['energy_omega_dot_A'])/a['energy_omega_dot_A']<1.e-3


def test_no_periodic_wraparound_velocity_field():
    s=FreeSpaceNumPy(n=16,box=6)
    w=np.zeros((3,16,16,16));w[2,5,5,5]=1.
    A=s.potential(w)
    # Green-function potential from a single source decreases with distance.
    assert A[2,5,6,5]>A[2,5,10,5]>0
    assert A[2,5,6,5]>A[2,5,5,15]>0


def test_torch_cpu_parity_when_available():
    torch=pytest.importorskip('torch')
    from free_euler.torch_space import FreeSpaceTorch
    s=FreeSpaceNumPy(n=12,box=6);r=FreeSpaceTorch(n=12,box=6,backend='cpu',precision='float64')
    w=gaussian_vorticity([ring(n=64)],n=12,box=6,sigma=.5,max_samples=64)
    s.set_omega(w,enforce_solenoidal=True);r.set_omega(s.omega)
    assert np.allclose(s.fields()[1],r.fields()[1].detach().cpu().numpy(),atol=1e-12)
    s.step(.002);r.step(.002)
    assert np.allclose(s.omega,r.get_omega_numpy(),rtol=1e-11,atol=1e-11)


def test_preflight_cannot_silently_pass(monkeypatch):
    monkeypatch.delenv('SST_EULER_GENERATOR',raising=False)
    monkeypatch.delenv('SST_CANONICAL_FRAMEWORK',raising=False)
    assert preflight()['status']=='PREFLIGHT_BLOCKED'
