import numpy as np
from trefoil_clock.cpu import EulerCPU
from trefoil_clock.g3g4 import (LeanEulerCPU,ReturnMonitor,action,galilean_residual,
                                tangent_consistency,memory_plan,rk4_base_step)
from trefoil_clock.geometry import centerline_vorticity,background_velocity

def example(n=8):
    a=LeanEulerCPU(n,5.0)
    w=centerline_vorticity(n,5.,.3,Gamma=1.)
    u=a.from_vorticity(w)
    return a,u

def test_lean_matches_legacy_field_and_step():
    n=8;s,u=example(n);ref=EulerCPU(n,5)
    assert np.linalg.norm(s.rhs(u)-ref.rhs(u))/max(np.linalg.norm(ref.rhs(u)),1e-20)<1e-12
    assert np.linalg.norm(s.curl(u)-ref.curl(u))<1e-11
    dt=1e-4
    z=np.zeros_like(u)
    a=rk4_base_step(s,u,dt)
    b,_=ref.joint_step(u,z,dt)
    assert np.linalg.norm(a-b)/max(np.linalg.norm(b),1e-20)<1e-12

def test_g3_return_identical_and_integer_translation():
    s,u=example(8);m=ReturnMonitor(s,u)
    r=m.compare(u,0)
    assert r['grid_shift_relative_residual']<1e-7
    rolled=np.roll(u,2,axis=1)
    r=m.compare(rolled,.1)
    assert r['grid_shift_relative_residual']<1e-7
    assert np.isclose(r['grid_shift_xyz'][0],2*s.h)
    assert not r['material_orbit_certified']

def test_tangent_action_and_galilean_noncircular_controls():
    s,u=example(8)
    v=s.project(np.roll(u,1,axis=2)-u)
    assert tangent_consistency(s,u,v,1e-5)<1e-7
    velocity=[.075,-.032,.004]
    assert galilean_residual(s,u,velocity,v)<1e-8
    a=action(s,u,v,velocity)
    b=s.linear_rhs(u,v)+sum(velocity[i]*s.gradient(v,i) for i in range(3))
    assert np.linalg.norm(a-s.project(b))/max(np.linalg.norm(b),1e-20)<1e-10

def test_inertial_wave_advected_mode_phase_exact():
    # An analytic Euler manufactured case: uniform U advects a transverse mode.
    s=LeanEulerCPU(8,4)
    U=.2
    base=background_velocity(8,4,uniform=(U,0,0))
    xv=np.arange(8)*s.h
    v=np.zeros_like(base);v[1]=np.sin(2*np.pi*xv/4)[:,None,None]
    j=action(s,base,v)
    predicted=-U*s.gradient(v,0)
    assert np.linalg.norm(j-predicted)/np.linalg.norm(predicted)<1e-10
    # Galilean shift is an observed coordinate frequency, NOT intrinsic clock.
    assert np.linalg.norm(action(s,base,v,(U,0,0)))<1e-10

def test_streaming_memory_preflight_and_hard_status():
    m=memory_plan(128,storage_samples=300,arpack_vectors=12,cap_gib=8,gpu_cap_gib=10)
    assert m['naive_full_snapshot_store_gib']>m['v013_snapshot_store_gib']
    assert m['k_vector_persistent_saved_mib']>0
    m256=memory_plan(256,arpack_vectors=12,cap_gib=8,gpu_cap_gib=10)
    assert m256['legacy_native_gpu_screen']=='BLOCKED_ESTIMATED_VRAM'
    assert m256['qualifying_gpu_eigenmode_path']=='NOT_IMPLEMENTED'


def test_matrix_free_ritz_manufactured_uniform_advection():
    from trefoil_clock.g3g4 import ritz_diagnostic
    s=LeanEulerCPU(8,4)
    base=background_velocity(8,4,uniform=(.2,0,0))
    r=ritz_diagnostic(s,base,(0,0,0),nev=2,ncv=8,maxiter=30,cpu_memory_cap_gib=1)
    assert r["status"]=="RITZ_DIAGNOSTIC_ONLY"
    assert len(r["eigenvalue_samples"])==2
    assert max(x["residual_2norm"] for x in r["eigenvalue_samples"])<1e-7
    assert all(x["real_growth_rate"]<1e-7 for x in r["eigenvalue_samples"])
    assert not r["material_mode_certified"]
