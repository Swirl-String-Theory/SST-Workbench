"""Unit tests for v0.1.4 tracer and topology-screening code; not science certification."""
from __future__ import annotations
import json
import numpy as np
import pytest
from trefoil_clock.g3g4 import LeanEulerCPU
from trefoil_clock.material_tube import (
 material_seed, interpolate_periodic,paired_rk4_step,knot_determinant,
 nonlocal_clearance,optimal_rigid_return,cyclic_shape_return,
 TrueReturnMonitor,tube_section_observables)


def test_trefoil_has_expected_knot_determinant_three():
    c,r=material_seed()
    res=knot_determinant(c)
    assert res['knot_determinant']==3
    assert len(res['crossings_by_projection'])>=2


def test_unknot_has_determinant_one():
    t=np.arange(96)*2*np.pi/96
    c=np.stack([np.cos(t),np.sin(t),np.zeros(len(t))],axis=-1)
    assert knot_determinant(c)['knot_determinant']==1


def test_trefoil_rotation_translation_preserves_determinant():
    c,_=material_seed()
    Q=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
    assert knot_determinant(c@Q+np.array([.5,-.2,.1]))['knot_determinant']==3


def test_initial_geometry_clearance_and_sections():
    c,r=material_seed(points=64,ring_points=8,ring_radius=.06)
    gap=nonlocal_clearance(c,3,5.)['minimum_nonlocal_segment_distance']
    assert 0.29<gap<0.32
    area=tube_section_observables(c,r)
    assert area['ring_orientation_positive']
    assert area['ring_signed_area_min']>0


def test_shape_registration_with_proper_rotation_and_shift():
    c,_=material_seed(64,8)
    b=np.roll(c,3,axis=0)
    d=cyclic_shape_return(c,b)
    assert d['shape_residual']<1e-10
    assert optimal_rigid_return(c,c)['material_label_rigid_residual']<1e-10


def test_periodic_trilinear_constant_and_wrapping():
    n=8;u=np.zeros((3,n,n,n));u[:]=np.array([.7,-.4,.2])[:,None,None,None]
    xyz=np.array([[0.12,-1.34,.24],[3.6,-2.9,5.01]])
    got=interpolate_periodic(u,xyz,5.)
    assert np.allclose(got,np.array([.7,-.4,.2])[None,:]);assert np.allclose(got,interpolate_periodic(u,xyz+5,5))


def test_paired_rk4_constant_velocity_moves_materials():
    s=LeanEulerCPU(8,5.)
    u=np.zeros((3,8,8,8));u[0]=.27;u[1]=-.14
    X=np.array([[1.1,.2,.3],[-2.3,.6,.9]])
    dt=.1
    un,xn=paired_rk4_step(s,u,X,dt)
    assert np.max(np.abs(xn-X-dt*np.array([.27,-.14,0])))<1e-12
    assert np.max(np.abs(un-u))<1e-12


def test_online_return_rejects_monotonic_short_time():
    t=TrueReturnMonitor(earliest_time=.001,min_excursion=.05,relative_return_tolerance=.01)
    for j,r in enumerate([0.001,.002,.003,.004,.005]):t.observe((j+1)*.001,r)
    assert t.result()['candidate_count']==0
    assert t.result()['local_minima_count']==0


def test_online_return_rejects_preexcursion_minimum():
    t=TrueReturnMonitor(earliest_time=.001,min_excursion=.05,relative_return_tolerance=.01)
    for j,r in enumerate([.02,.005,.03,.08,.09]):t.observe((j+1)*.001,r)
    assert t.result()['candidate_count']==0


def test_online_return_accepts_interior_minimum_only_after_excursion():
    t=TrueReturnMonitor(earliest_time=.001,min_excursion=.05,relative_return_tolerance=.01)
    for j,r in enumerate([.06,.02,.006,.03]):t.observe((j+1)*.001,r)
    assert t.result()['candidate_count']==1
    assert t.result()['best_candidate']['time']==.003
    assert not t.result()['periodic_orbit_certified']


def test_online_monitor_memory_bounded():
    t=TrueReturnMonitor(earliest_time=.001,min_excursion=.05,relative_return_tolerance=.01)
    for j in range(1000):t.observe((j+1)*.001,.1 if j%2==0 else .005)
    assert len(t.recent)<=3
    assert len(t.local_minima)<=16
    assert t.result()['local_minima_count']>100


def test_exclusion_and_invalid_seeding():
    with pytest.raises(ValueError):material_seed(points=8)
    with pytest.raises(ValueError):nonlocal_clearance(np.zeros((4,3)))


def test_end_to_end_one_step_create_only(tmp_path):
    from scripts.g3_material_tracker import run
    cfg={'N':8,'L':5.,'dt':.0001,'steps':1,'core_radius':.12,'B0':.154,
         'material_marker_radius':.06,'tracer_points':24,'ring_points':4,
         'cfl_limit':.15,'sample_every':1,'ram_cap_gib':4}
    o=tmp_path/'run'
    r=run(cfg,o)
    assert r['G3']['status']=='UNRESOLVED'
    assert r['G4']['status']=='BLOCKED_G3'
    assert r['G3']['initial_knot_determinant']==3
    assert not r['G3']['necessary_criteria']['core_resolution_gte_four_cells']
    assert len((o/'material_stream.jsonl').read_text().splitlines())==2
    with pytest.raises(FileExistsError):run(cfg,o)


def test_kelvin_polygon_loop_uniform_flow_zero():
    from trefoil_clock.material_tube import material_loop_circulation
    c,r=material_seed(24,8)
    s=LeanEulerCPU(8,5.)
    u=np.zeros((3,8,8,8));u[:]=np.array([.7,.2,-.1])[:,None,None,None]
    assert np.max(np.abs(material_loop_circulation(s,u,r)))<1e-12


def test_shear_flow_advection_and_preserved_trefoil_determinant():
    from trefoil_clock.geometry import background_velocity
    s=LeanEulerCPU(16,5.)
    u=background_velocity(16,5.,amplitude=.04)
    c,r=material_seed(32,4)
    t=.001
    un,x=paired_rk4_step(s,u,c,t)
    assert knot_determinant(x)['knot_determinant']==3
    assert np.linalg.norm(un-u)<1e-10
