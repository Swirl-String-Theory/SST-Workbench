"""Independent numerical tests for A075 v0.2.13; no physical claims."""
import math
import numpy as np
import pytest
from ruban_equilibrium.core import torus, derivative
from ruban_equilibrium.free_gauge_nk import GaugeSlice,axial_spin
from ruban_equilibrium.independent_quadrature import (spectral_at,quadrature_nodes,
        weighted_biot_savart,field_gauss,field_periodic,independent_error,local_coefficient,_numba_sum)
from ruban_equilibrium.qualification_v0213 import assess,source_candidate
from ruban_equilibrium.gauge_linearization import gauge_flow,linearize


def test_interpolation_exact_trig_torus():
    x=torus(77/500,128)
    th=np.arange(128)*np.pi/64
    assert np.max(np.abs(spectral_at(x,th,0)-x))<1e-12
    assert np.max(np.abs(spectral_at(x,th,1)-derivative(x)))<1e-11
    assert np.max(np.abs(spectral_at(x,th,2)-derivative(x,2)))<1e-9


def test_composite_gauss_weights_and_off_grid_nodes():
    for k in (2,4,6,8):
        t,w=quadrature_nodes(32,k)
        assert abs(w.sum()-2*np.pi)<1e-12
        assert np.max(np.abs(t-np.round(t/(2*np.pi/32))*(2*np.pi/32)))>1e-4
        assert abs(np.sum(w*np.cos(3*t)))<1e-13


def test_rectangular_numba_matches_independent_numpy():
    x=torus(.154,48)
    t,w=quadrature_nodes(48,4)
    src=spectral_at(x,t)
    dl=spectral_at(x,t,1)*w[:,None]
    a=weighted_biot_savart(x,src,dl,.05,accelerator=False)
    b=weighted_biot_savart(x,src,dl,.05,accelerator=True)
    assert np.max(np.abs(a-b))<2e-12
    assert len(src)==4*len(x)
    if _numba_sum is not None:
        # This catches the old mistaken range(target_count) inner loop.
        assert np.max(np.abs(b))>.01


def test_gauss6_cross_quadrature_converges_for_smooth_torus():
    e=[independent_error(torus(.154,n),accelerator=False) for n in (64,128,256)]
    assert e[2]['trap_gauss4_normal_rms']<e[1]['trap_gauss4_normal_rms']
    assert e[1]['trap_gauss4_normal_rms']<e[0]['trap_gauss4_normal_rms']
    assert e[-1]['gauss4_gauss6_normal_rms']<1e-5


def test_delta_changes_local_coefficient_to_keep_lambda_fixed():
    L=7/5+.5*np.log(200)
    for d in (.04,.05,.06):
        assert abs(2*local_coefficient(d)+np.log(1/d)-L)<1e-13


def test_a007_and_parent_candidate_provenance_roundtrip():
    x,ref,disp,vel,digest,g=source_candidate(1024)
    assert x.shape==(1024,3)
    assert len(digest)==64
    assert np.max(np.abs(g.phase_orthobasis.T @ disp.ravel()))<1e-4


def test_assessment_fails_closed_without_parent_newton_success():
    row=lambda n:{'N':n,'delta':.05,'max_segment_over_delta':.20,
                   'epsilon_trapezoid':1e-9,'epsilon_gauss4':1e-9,'epsilon_gauss6':1e-9,
                   'quad_trap_gauss6_normal_rms':1e-12,'quad_gauss4_gauss6_normal_rms':1e-12,
                   'U_gauss6':1.,'Omega_gauss6':2.}
    a=assess([row(512),row(1024),row(2048)],{'verified':True},'LINESEARCH_STALLED')
    assert a['gates']['G5_parent_newton_success'] is False
    assert a['linear_spectral_status']=='BLOCKED_UNQUALIFIED_BASE_STATE'
    b=assess([row(512),row(1024),row(2048)],{'verified':True},'FINITE_N_CANDIDATE',independent_roots=True)
    assert b['numerically_qualified_relative_equilibrium'] is True
    assert b['mathematical_exact_equilibrium_proven'] is False


def test_gauge_cancels_rigid_axial_motion():
    x=torus(.154,32)
    g=GaugeSlice.from_reference(x)
    v=lambda q: 3*np.broadcast_to([0.,0.,1.],q.shape)+.5*axial_spin(q)
    flow, meta=gauge_flow(g,np.zeros(64),v)
    assert np.max(np.abs(flow))<1e-11
    assert abs(meta['U']-3)<1e-11
    assert abs(meta['Omega']-.5)<1e-11
    assert meta['phase_flow_norm']<1e-11


def test_gauge_reduced_jacobian_synthetic_damping():
    n=32
    x=torus(.154,n)
    g=GaugeSlice.from_reference(x)
    rate=.37
    vel=lambda q: -rate*(q-x)+1.4*np.broadcast_to([0.,0.,1.],q.shape)+.2*axial_spin(q)
    a=linearize(g,np.zeros(2*n),velocity_function=vel,h=1e-5)
    assert a['spectrum_kind']=='FULL_GAUGE_REDUCED_FINITE_N'
    assert a['dof']==2*n-2
    assert len(a['eigenvalues'])==a['dof']
    assert max(abs(a['eigenvalues']+rate))<1e-7


def test_refuse_bad_gauged_base():
    n=32;x=torus(.154,n);g=GaugeSlice.from_reference(x)
    with pytest.raises(RuntimeError,match='Spectrum prohibited'):
        linearize(g,np.zeros(2*n),h=1e-5)
