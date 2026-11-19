"""A080 v0.3.7: actual integrated time points, no hidden interpolation."""
import math
import numpy as np
import pytest
from experiment.growth_fit_v037 import (fit_growth,observation_times,schedule_dt,
        normalize_observation_time,compare_on_common_times,CONTRACT_SHA256,OBSERVATION_FRACTIONS)

def curve(dt,T=.035,slope=.0031):
    t=0.;times=[t];count=0
    while t<T-1e-13:
        h=schedule_dt(t,min(dt,T-t),T)
        assert h>0
        t=normalize_observation_time(t+h,T)
        times.append(t);count+=1
        assert count<300
    t=np.array(times)
    return t,1e-4*np.exp(slope*t)

def test_primary_six_real_exact_no_interpolation_and_receipts():
    old=[]
    for dt in (.0035,.00175,.000875):
        t,d=curve(dt)
        result=fit_growth(t,d,t_end=.035)
        assert result['status']=='ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID'
        assert result['sigma']==pytest.approx(.0031,abs=3e-12)
        assert len(result['raw_sample_indices'])==6
        assert np.array_equal(t[result['raw_sample_indices']],np.asarray(observation_times(0,.035)))
        assert result['interpolation_used_in_primary'] is False
        assert len(result['actual_fit_evidence_sha256'])==64
        assert len(result['raw_trajectory_sha256'])==64
        old.append(result)
    assert compare_on_common_times(old[0],old[1])['status']=='COMMON_REAL_TIME_GRID_MATCH'
    assert len({r['contract_sha256'] for r in old})==1
    assert old[0]['raw_sample_indices']!=old[1]['raw_sample_indices']

def test_unscheduled_points_fail_closed_even_if_interpolated_v036_exists():
    t=np.arange(11,dtype=float)*.00349
    t[-1]=.035
    d=1e-4*np.exp(.0012*t)
    r=fit_growth(t,d,t_end=.035)
    assert r['status']=='UNQUALIFIED'
    assert r['reason']=='MISSING_ACTUAL_OBSERVATION_TIMES'
    assert r['sigma'] is None
    assert r['interpolated_v036_diagnostic']['sigma'] is not None

def test_sparse_five_steps_unqualified():
    t=np.linspace(0,.035,6)
    d=1e-4*np.exp(.002*t)
    fit=fit_growth(t,d,t_end=.035)
    assert fit['status']=='UNQUALIFIED' and fit['sigma'] is None
    assert fit['reason']=='MISSING_ACTUAL_OBSERVATION_TIMES'

def test_malformed_nonfinite_fails_closed():
    t,d=curve(.0035)
    for tt,dd in ((t,np.zeros_like(d)),(t,np.full_like(d,np.nan)),(t[::-1],d), (t[:-1],d[:-1])):
        assert fit_growth(tt,dd,t_end=.035)['status']=='UNQUALIFIED'

def test_contract_mismatch_rejected():
    t,d=curve(.0035)
    a=fit_growth(t,d,t_end=.035);b=dict(a)
    b['contract_sha256']='WRONG'
    with pytest.raises(ValueError,match="FIT_CONTRACT_MISMATCH"):compare_on_common_times(a,b)
    b=dict(a);b['actual_measurement_times']=[x+.001 for x in b['actual_measurement_times']]
    with pytest.raises(ValueError):compare_on_common_times(a,b)

def test_gpu_and_cpp_and_python_explicitly_reference_same_clock_contract():
    from pathlib import Path
    root=Path(__file__).parents[1]
    for rel in ('experiment/euler_twist.py','experiment/euler_gpu.py','experiment/gpu_precision_lanes.py'):
        st=(root/rel).read_text()
        assert 'schedule_dt' in st and 'normalize_observation_time' in st
    assert 'constexpr std::array<double,6> fractions={0.30,0.40,0.50,0.60,0.70,0.80}' in (root/'native/cpp/native.cpp').read_text()
    for rel in ('experiment/euler_twist.py','experiment/euler_cpp.py','experiment/euler_gpu.py','experiment/gpu_precision_lanes.py'):
        assert 'growth_fit_v037 import fit_growth' in (root/rel).read_text()

def test_time_schedule_with_variable_cfl_still_observes_six_points():
    t=0;T=.035;ts=[0]
    for j in range(500):
        if t>=T-1e-13:break
        # variable arbitrary max dt
        raw=.001+.0009*(1+math.sin(j))
        dt=schedule_dt(t,min(raw,T-t),T)
        t=normalize_observation_time(t+dt,T)
        ts.append(t)
    else:pytest.fail('schedule failed to reach T')
    t=np.asarray(ts)
    assert len(t)<500
    result=fit_growth(t,1e-4*np.exp(.004*t),t_end=T)
    assert result['status']=='ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID'


def test_old_ten_vs_twenty_step_physical_time_comparison_uses_exact_raw_points():
    first=[]
    for h in [.0035,.00175]:
        t=np.linspace(0,.035,round(.035/h)+1)
        d=1e-4*np.exp((.0007+0.0001*t)*t)
        first.append(fit_growth(t,d,t_end=.035))
    assert first[0]['status']==first[1]['status']=='ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID'
    assert first[0]['primary_time_grid']==first[1]['primary_time_grid']
    assert np.array_equal(np.asarray(first[0]['actual_measurement_times']),np.asarray(first[1]['actual_measurement_times']))
