import math
import numpy as np
import pytest
from kelvin3g.physics import (CANON, rankine_vtheta, gaussian_vtheta, gaussian_gamma_enclosed,
    core_match, cascade_metrics, ring_midpoints, rotation_matrix,
    filament_energy_gradient_proxy, ring_orientation_control,force_orientation_metrics)
from kelvin3g.runner import spectral_control,core_control,preflight

def test_gamma_dimension_and_canon():
    assert abs(CANON['gamma0_m2_s']-9.683619203488876e-9)<1e-20

def test_rankine_analytic_interface():
    a=.154;gamma=2*np.pi
    assert np.isclose(rankine_vtheta(np.array([a]),a,gamma)[0],gamma/(2*np.pi*a))

def test_gaussian_uses_enclosed_circulation():
    a=.154;gamma=2*np.pi
    c=gaussian_gamma_enclosed(np.array([a]),a,gamma)[0]
    v=gaussian_vtheta(np.array([a]),a,gamma)[0]
    assert c/gamma == pytest.approx(1-math.exp(-1))
    assert 2*math.pi*a*v == pytest.approx(c)
    assert v != pytest.approx(gamma/(2*math.pi*a))

def test_core_matching_smooth():
    a=.154;r=np.sort(np.r_[np.linspace(.02,a-.001,100),np.linspace(a+.001,.45,100)])
    m=core_match(r,gaussian_vtheta(r,a,2*np.pi),a)
    assert m['epsilon_match']<1e-3

def test_core_matching_rejects_jump():
    r=np.sort(np.r_[np.linspace(.02,.153,100),np.linspace(.155,.45,100)])
    v=rankine_vtheta(r,.154,2*np.pi)
    v[r>.154]+=0.3
    assert core_match(r,v,.154)['epsilon_match']>.04

def test_core_matching_rejects_too_few_points():
    with pytest.raises(ValueError):core_match([.1,.2],[1,2],.154)

def test_control_contracts():
    assert all(core_control()['assertions'].values())
    assert all(spectral_control(24)['assertions'].values())

def test_spectral_high_fraction():
    m=spectral_control(32)['metrics']
    expected=0.01/1.01
    assert m['eta_uv'][0] == pytest.approx(expected,abs=1e-12)
    assert m['max_relative_divergence']<1e-13

def test_spectrum_rejects_shape():
    with pytest.raises(ValueError):cascade_metrics(np.zeros((2,8,8,8)),1,1)

def test_spectrum_kcut_fixed_in_physical_units():
    # 2pi box -> k=1, independent of N.
    for n in [16,32]:
        x=np.arange(n)*2*np.pi/n
        y=np.broadcast_to(x[None,:,None],(n,n,n))
        u=np.zeros((1,n,n,n,3));u[0,...,0]=np.sin(y)
        m=cascade_metrics(u,2*np.pi,2.)
        assert m['eta_uv'][0] == pytest.approx(0.,abs=1e-14)

def test_rotation_is_proper():
    q=np.array([.2,-.3,.4,.5]); R=rotation_matrix(q)
    assert np.max(abs(R.T@R-np.eye(3)))<1e-12
    assert np.linalg.det(R)==pytest.approx(1.)

def test_filament_proxy_finite():
    x,dl=ring_midpoints(24)
    v=filament_energy_gradient_proxy(x,dl,x,dl,4,.1)
    assert np.isfinite(v)

def test_proxy_force_matches_energy_finite_difference():
    # Independent finite-difference check of U = prefactor sum(dl_i.dl_j)/sqrt(r^2+a^2).
    x,dl=ring_midpoints(30);d=4.;a=.1
    def H(dist):
        r=x[None,:,:]+np.array([0,0,dist])[None,None,:]-x[:,None,:]
        return (1/(4*np.pi))*np.sum((dl@dl.T)/np.sqrt(np.sum(r*r,axis=-1)+a*a))
    fp=filament_energy_gradient_proxy(x,dl,x,dl,d,a)
    ffd=-(H(d+1e-4)-H(d-1e-4))/(2e-4)
    assert fp==pytest.approx(ffd,rel=2e-8)

def test_orientation_has_deterministic_data():
    a=ring_orientation_control(n_segments=24,rotations=8,distances=(4.,6.),seed=1)
    b=ring_orientation_control(n_segments=24,rotations=8,distances=(4.,6.),seed=1)
    assert a==b
    assert a['kind'].endswith('_proxy')

def test_farfield_force_metrics():
    data=[]
    for d in [3,4,5,6]:
        for i in range(12):data.append({'distance':d,'orientation_id':str(i),'force_radial':2/d**2*(1+(.1 if i%2==0 else -.1))})
    m=force_orientation_metrics(data)
    assert m['fitted_force_exponent']==pytest.approx(2.0,rel=1e-12)
    assert m['points'][-1]['epsilon_orient']>.09

def test_orientation_zero_average_not_divide_by_zero():
    rows=[{'distance':1,'orientation_id':str(i),'force_radial':1 if i%2 else -1} for i in range(8)]
    m=force_orientation_metrics(rows)
    assert m['points'][0]['epsilon_orient'] is None
    assert m['points'][0]['mean_resolved'] is False

def test_preflight_never_passes_without_source_attestation():
    p=preflight();assert p['status'] in ('BLOCKED','UNRESOLVED')
    assert not p['checks']['framework']['source_hashes_certified']
