"""Numerical physics and negative controls, not experimental validation."""
import json
from pathlib import Path
from dataclasses import replace
import numpy as np
import pytest
from experiment.magnetostatics import config_objects,Magnet
from experiment.photothermal import read_input,simulate_thermal,thermal_arrays,linearized_mechanics,simulate_coupled,coefficient_maps
ROOT=Path(__file__).resolve().parents[1]
BASE,CFG=read_input(ROOT)
MAG,G=config_objects(BASE)

def test_explicit_stability_and_physical_units():
    p=thermal_arrays(G,CFG)
    assert 0<p['stability_factor']<1
    assert p['cap_areal']>0
    assert 0<p['effective_absorbed_W']<CFG['laser']['absorptance']*CFG['laser']['power_W']

def test_zero_laser_exact_null():
    r=simulate_thermal(G,CFG,override_power=0)
    assert np.max(abs(r['deltaT_final_K']))==0
    assert r['thermal_energy_J']==0

def test_thermal_energy_balance():
    r=simulate_thermal(G,CFG)
    assert abs(r['energy_balance_relative'])<1e-10
    assert r['deltaT_final_K'].max()>0
    assert np.min(r['deltaT_final_K'])>=0

def test_laser_power_scaling_for_linear_heat_equation():
    a=simulate_thermal(G,CFG)
    b=simulate_thermal(G,CFG,override_power=CFG['laser']['power_W']/2)
    np.testing.assert_allclose(b['deltaT_final_K'],a['deltaT_final_K']/2,rtol=1e-10)

def test_pole_reversal_does_not_change_anisotropic_energy():
    mech=linearized_mechanics(MAG,G,CFG)
    q=mech['q0'];pts=mech['pts']
    inv=replace(MAG,pole_inverted=True)
    x=coefficient_maps(q,MAG,G,pts,8)
    y=coefficient_maps(q,inv,G,pts,8)
    np.testing.assert_allclose(x[0],y[0],rtol=1e-13,atol=1e-24)
    np.testing.assert_allclose(x[1],y[1],rtol=1e-13,atol=1e-24)

def test_six_dof_responds_but_not_full_stability():
    mech=linearized_mechanics(MAG,G,CFG)
    r=simulate_coupled(MAG,G,CFG,mech)
    assert len(r['checkpoints'])==4
    assert any(abs(x)>1e-10 for x in r['dof_endpoint'][:3])
    assert float(np.min(mech['eigenvalues_of_normalized_K_s2']))<0
    assert abs(r['energy_balance_relative'])<1e-10

def test_disable_optothermal_chi_coupling_removes_driven_force():
    c=json.loads(json.dumps(CFG))
    c['susceptibility']['dchi_perpendicular_dT_per_K']=0
    c['susceptibility']['dchi_parallel_dT_per_K']=0
    mech=linearized_mechanics(MAG,G,c)
    assert np.max(np.abs(mech['sensitivity']))==0
    r=simulate_coupled(MAG,G,c,mech)
    assert np.max(np.abs(r['dof_endpoint']))<1e-8

def test_bad_explicit_heat_step_rejected():
    c=json.loads(json.dumps(CFG));c['heat']['dt_s']=0.01;c['heat']['final_time_s']=.08
    with pytest.raises(ValueError):thermal_arrays(G,c)

def test_linear_chi_parameter_not_imported_from_sst():
    assert CFG['evidence_class']=='synthetic_control'
    assert CFG['validation']['no_sst_claim'] is True
