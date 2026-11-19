"""Prevent regression of v0.2.3 temporal reversed-rung gate; no Euler."""
import numpy as np
import pytest
from dataclasses import replace
from src.suite import convergence_summary, scenarios
from src.gate_recheck import recheck_archive
from src.analysis import InvalidEvidence


def _synthetic_records(coefficients, n=61):
    # Three time-step levels ordered ascending (fine/medium/coarse).
    ref=next(s for s in scenarios('convergence') if s.id=='spatial_096')
    result={ref.id:{'scenario':ref,'trace':{
        't':np.linspace(0,ref.final_time,n),
        'q':-0.002*np.linspace(0,1,n)}}}
    for step in (0.003,0.001):
        s=replace(ref,id=f'temporal_{round(step*1e6):04d}us',family='temporal',dt=step)
        t=np.linspace(0,s.final_time,n)
        q=-0.002*(t/s.final_time)+coefficients[step]*(t/s.final_time)**2
        result[s.id]={'scenario':s,'trace':{'t':t,'q':q}}
    return result


def test_temporal_improving_fine_pair_passes_and_legacy_direction_would_fail():
    rec=_synthetic_records({0.001:0.000001,0.003:0.000009})
    # Reference at .002 has zero deviation; fine-medium=1e-6,
    # medium-coarse=9e-6; previous code erroneously rejected this.
    result=convergence_summary(rec)['temporal']
    assert result['status']=='SCREEN_PASS'
    assert result['levels']==[0.001,0.002,0.003]
    assert result['evaluated_pair']=='first_pair'
    assert result['refinement_order']=='ascending_dt_fine_to_coarse'
    assert result['first_pair']['max_absolute_q_difference'] < result['last_pair']['max_absolute_q_difference']


def test_temporal_nonimproving_fine_pair_fails():
    rec=_synthetic_records({0.001:0.000009,0.003:0.000001})
    assert convergence_summary(rec)['temporal']['status']=='SCREEN_FAIL'


def test_temporal_refined_difference_exceeds_threshold_fails():
    rec=_synthetic_records({0.001:0.0002,0.003:0.0004})
    assert convergence_summary(rec,threshold=0.05)['temporal']['status']=='SCREEN_FAIL'


def test_temporal_inadequate_samples_cannot_pass():
    rec=_synthetic_records({0.001:0.000001,0.003:0.000009},n=11)
    assert convergence_summary(rec)['temporal']['status']=='NOT_EVALUABLE'


def test_spatial_gate_direction_unchanged():
    run=scenarios('convergence')
    spatial=[s for s in run if s.family=='spatial']
    rec={}
    for sc,coeff in zip(spatial,(0.000009,0.000003,0.000001)):
        t=np.linspace(0,sc.final_time,61)
        rec[sc.id]={'scenario':sc,'trace':{'t':t,'q':-0.002*(t/sc.final_time)+coeff*(t/sc.final_time)**2}}
    r=convergence_summary(rec)['spatial']
    assert r['status']=='NOT_RESOLVED' # resolution guard maintained
    assert r['evaluated_pair']=='last_pair'
    assert r['last_pair']['max_absolute_q_difference']<r['first_pair']['max_absolute_q_difference']


def test_g5_recheck_rejects_missing_archive_without_solver(tmp_path):
    with pytest.raises(FileNotFoundError):
        recheck_archive(tmp_path/'no.zip')
