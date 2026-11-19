"""Kelvin v0.1.6 software/analytic checks, NOT N256 science certification."""
import json
import numpy as np
import pytest
from trefoil_clock.g3g4 import LeanEulerCPU
from trefoil_clock.material_tube import interpolate_periodic
from trefoil_clock.kelvin_convergence import (validate_ladder,make_shared_material_seed,
    circulation_for_levels,summarize_circulations,compare_time_levels)
from scripts.kelvin_stage import start_config,run_stage
from scripts.kelvin_campaign import run_campaign

BASE={"N":8,"L":5.,"R0":1.,"B0":.154,"Gamma":2*np.pi,
      "core_radius":.12,"marker_radius":.06,"tracer_points":24,
      "marker_counts":[8,16,32],"background_multiplier":1,
      "shear_amplitude":.05,"dt":.00025,"steps":1,
      "cfl_limit":.15,"minimum_core_cells":4.,"memory_policy":"runtime_allocation_no_estimate_block"}


def test_marker_ladder_validation():
    assert validate_ladder([8,16,32])==(8,16,32)
    for wrong in ([8,16],[8,17,32],[8,8,16],[32,16,8]):
        with pytest.raises(ValueError):validate_ladder(wrong)


def test_multiresolution_same_center_and_nested_angles():
    xyz,sections=make_shared_material_seed(24,[8,16,32],.06,.154,1.,5.)
    assert xyz.shape == (24*(1+8+16+32),3)
    a=xyz[sections[8]].reshape(24,8,3)
    b=xyz[sections[16]].reshape(24,16,3)
    c=xyz[sections[32]].reshape(24,32,3)
    assert np.allclose(a,b[:,::2]) and np.allclose(a,c[:,::4])


def test_uniform_flow_closed_material_circulation_zero_all_ladders():
    xyz,sections=make_shared_material_seed(24,[8,16,32],.06,.154,1.,5.)
    s=LeanEulerCPU(8,5.)
    u=np.zeros((3,8,8,8));u[0]=.2;u[1]=.5;u[2]=-.3
    for shift in (0.0,.1):
        cc=circulation_for_levels(s,u,xyz+shift*np.array([.2,.5,-.3]),sections,24)
        for v in cc.values():assert np.max(np.abs(v))<1e-14


def test_exact_stationary_shear_analytic_lagrangian_transport():
    """u_x(y) is an exact stationary incompressible Euler shear (in continuum).

    The numerical trilinear interpolant is not a continuum Euler flow. Thus test
    only requires finite, decreasing chord-quadrature error for a smooth test.
    """
    L=5.;n=64;s=LeanEulerCPU(n,L)
    y=-L/2+(np.arange(n)+.5)*L/n
    u=np.zeros((3,n,n,n));u[0]=.3*np.sin(2*np.pi*y/L)[None,:,None]
    xyz,sections=make_shared_material_seed(24,[8,16,32],.06,.154,1.,L)
    start=circulation_for_levels(s,u,xyz,sections,24)
    # For a stationary x-shear, each tracer's y,z is fixed and its x velocity
    # is constant on its entire trajectory. This is analytic advective transport.
    xyz_end=xyz+.2*interpolate_periodic(u,xyz,L)
    end=circulation_for_levels(s,u,xyz_end,sections,24)
    r=summarize_circulations(start,end)
    assert r['quadrature']['initial_max_16like_32like'] < r['quadrature']['initial_max_8like_16like']
    assert r['quadrature']['final_max_16like_32like'] < r['quadrature']['final_max_8like_16like']
    assert not r['Kelvin_continuum_certified']


def test_temporal_schedule_keeps_end_time():
    a=start_config(BASE,'dt');b=start_config(BASE,'dt_half');c=start_config(BASE,'dt_quarter')
    assert a['steps']*a['dt']==pytest.approx(b['steps']*b['dt'])
    assert b['steps']*b['dt']==pytest.approx(c['steps']*c['dt'])
    assert (a['steps'],b['steps'],c['steps'])==(1,2,4)


def test_time_audit_rejects_mismatched_fields():
    template={'config':{'N':8,'L':5.,'R0':1.,'B0':.154,'Gamma':2*np.pi,
      'core_radius':.12,'marker_radius':.06,'tracer_points':24,
      'background_multiplier':1,'shear_amplitude':.05,'marker_counts':[8,16,32]},
      't_end':.001,'initial_field_sha256':'abcd','kelvin':{'per_marker_count':{'32':{'difference_per_loop':[1.,2.]}}}}
    z={k:json.loads(json.dumps(template)) for k in ('dt','dt_half','dt_quarter')}
    z['dt_half']['initial_field_sha256']='different'
    assert compare_time_levels(z)['status']=='INVALID_MISMATCHED_INITIAL_FIELDS'
    z['dt_half']['initial_field_sha256']='abcd';z['dt_quarter']['t_end']=.002
    assert compare_time_levels(z)['status']=='INVALID_MISMATCHED_FINAL_TIME'


def test_time_audit_requires_all_three_levels():
    assert compare_time_levels({})['status']=='INCOMPLETE'


def test_stage_create_only_and_outputs_are_explicit(tmp_path):
    out=tmp_path/'one'
    r=run_stage(BASE,'dt',out)
    assert r['status']=='COMPLETED_EXPLORATORY'
    assert r['G3']=='UNRESOLVED' and r['G4']=='BLOCKED_G3'
    assert r['samples']==2
    assert r['kelvin']['per_marker_count']['32']['max_abs_drift']>=0
    with pytest.raises(FileExistsError):run_stage(BASE,'dt',out)


def test_campaign_resume_does_not_overwrite_verified_stage(tmp_path):
    cfg=tmp_path/'cfg.json';cfg.write_text(json.dumps(BASE))
    dest=tmp_path/'campaign'
    r=run_campaign(cfg,dest,max_level='dt')
    assert not r['complete']
    first=(dest/'dt'/'KELVIN_STAGE.json').read_bytes()
    r=run_campaign(resume=dest,max_level='dt_quarter')
    assert r['complete']
    assert (dest/'dt'/'KELVIN_STAGE.json').read_bytes()==first
    assert r['time_convergence']['fixed_final_time_verified']
    assert r['G3']=='UNRESOLVED'


def test_config_mutation_is_blocked_on_resume(tmp_path):
    cfg=tmp_path/'cfg.json';cfg.write_text(json.dumps(BASE))
    dest=tmp_path/'campaign'
    run_campaign(cfg,dest,max_level='dt')
    c=json.loads((dest/'CAMPAIGN_CONFIG.json').read_text());c['Gamma']=12.
    (dest/'CAMPAIGN_CONFIG.json').write_text(json.dumps(c))
    with pytest.raises(RuntimeError,match='CAMPAIGN_CONFIG_MODIFIED'):
        run_campaign(resume=dest,max_level='dt_quarter')
