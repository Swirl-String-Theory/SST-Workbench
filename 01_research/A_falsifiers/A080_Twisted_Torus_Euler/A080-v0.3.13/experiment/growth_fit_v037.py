"""A080 v0.3.7 immutable observation-clock contract.

Primary: least-squares slope of log(d/d0) on six *actual integrated* field
states at physical times (0.30, 0.40, ..., 0.80)*T. Zero interpolation.
Legacy v0.3.6 12-point interpolation stays explicitly diagnostic.
When timestamps do not coincide with the signed observation schedule,
primary sigma is None. Output includes matched raw indices and SHA-256
receipts. This is a numerical observability gate, not physical certification.
"""
from __future__ import annotations
import bisect
import hashlib
import json
import math
import numpy as np
from experiment.growth_fit import fit_growth as fit_v036, legacy_fit_growth

SCHEMA='A080-GROWTH-FIT-3'
WINDOW=(0.25,0.80)
OBSERVATION_FRACTIONS=(0.30,0.40,0.50,0.60,0.70,0.80)
MATCH_TOL_REL=1.e-11
CONTRACT={'schema':SCHEMA,'window_fraction':list(WINDOW),
          'primary_observation_fractions':list(OBSERVATION_FRACTIONS),
          'primary_sample_source':'actual_euler_integrated_state_only',
          'interpolation_in_primary':False,'primary_sample_count':6,
          'observation_scheduler':'clip_CFL_and_dt_max_step_to_next_observation_target',
          'time_match_tolerance_relative_to_T':MATCH_TOL_REL,
          'regression':'centered_OLS_log_distance_ratio',
          'legacy_interpolated_twelve_point_fit':'diagnostic_only',
          'physical_certification':False}

def digest(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
CONTRACT_SHA256=digest(CONTRACT)

def observation_times(t_start,t_end):
    T=float(t_end)
    if not math.isfinite(T) or T<=0:raise ValueError('positive finite t_end required')
    return tuple(float(t_start)+T*f for f in OBSERVATION_FRACTIONS)

def schedule_dt(t,dt,t_end,t_start=0.0):
    """Shorten the NEXT real RK4 step, never synthesize an observed state."""
    if not (math.isfinite(t) and math.isfinite(dt) and dt>0):raise ValueError('invalid t/dt')
    target=observation_times(t_start,t_end)
    tol=MATCH_TOL_REL*t_end
    j=bisect.bisect_right(target,t+tol)
    if j<len(target):dt=min(dt,target[j]-t)
    return min(dt,t_start+t_end-t)

def normalize_observation_time(t,t_end,t_start=0.0):
    """Round only solver clocks within floating-point tolerance of a reached event."""
    for target in observation_times(t_start,t_end):
        if abs(t-target)<=2.e-13*max(t_end,1.):return target
    return t

def _ols(t,y):
    x=t-t.mean();z=y-y.mean();den=float(x@x)
    if not (den>0 and math.isfinite(den)):return None,None
    sigma=float((x@z)/den);res=z-sigma*x
    var=float(z@z)
    r2=float(1.-(res@res)/var) if var>1.e-20 else None
    return sigma,r2

def fit_growth(times,distances,*,t_end=None):
    # v0.3.6 retained for non-authoritative historical comparisons only.
    legacy=fit_v036(times,distances,t_end=t_end)
    out={'schema':SCHEMA,'contract_sha256':CONTRACT_SHA256,
         'status':'UNQUALIFIED','reason':None,'sigma':None,'fit_r2':None,
         'primary_time_grid':None,'actual_measurement_times':None,
         'raw_sample_indices':None,'log_distance_at_actual_times':None,
         'number_of_actual_matched_samples':0,
         'raw_trajectory_sha256':None,'actual_fit_evidence_sha256':None,
         'interpolation_used_in_primary':False,
         'interpolated_v036_diagnostic':legacy,
         'legacy_step_fit':legacy.get('legacy_step_fit'),
         'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY'}
    t=np.asarray(times,dtype=np.float64);d=np.asarray(distances,dtype=np.float64)
    if t.ndim!=1 or d.ndim!=1 or t.shape!=d.shape or len(t)<3:
        out['reason']='INVALID_SHAPE_OR_LENGTH';return out
    if not(np.all(np.isfinite(t)) and np.all(np.isfinite(d)) and np.all(d>0) and np.all(np.diff(t)>0)):
        out['reason']='NONFINITE_NONPOSITIVE_OR_NONMONOTONE';return out
    T=float(t_end) if t_end is not None else float(t[-1]-t[0]);duration=float(t[-1]-t[0])
    if not math.isfinite(T) or T<=0:
        out['reason']='INVALID_FINAL_TIME';return out
    if abs(duration-T)>1e-10*T:
        out['reason']='INCOMPLETE_PHYSICAL_FINAL_TIME';return out
    expected=np.asarray(observation_times(float(t[0]),T),dtype=np.float64)
    out['primary_time_grid']=expected.tolist()
    out['raw_trajectory_sha256']=digest({'times':t.tolist(),'distances':d.tolist()})
    tol=MATCH_TOL_REL*T
    ix=[]
    for wanted in expected:
        k=int(np.argmin(np.abs(t-wanted)))
        if abs(float(t[k]-wanted))>tol:break
        ix.append(k)
    if len(ix)!=len(expected) or len(set(ix))!=len(ix):
        out['number_of_actual_matched_samples']=len(ix)
        out['reason']='MISSING_ACTUAL_OBSERVATION_TIMES'
        return out
    y=np.log(d[ix]/d[0]);sigma,r2=_ols(t[ix],y)
    if sigma is None or not math.isfinite(sigma):
        out['reason']='ILL_CONDITIONED_LINEAR_FIT';return out
    receipt={'contract_sha256':CONTRACT_SHA256,'indices':ix,
             'expected_times':expected.tolist(),'actual_times':t[ix].tolist(),
             'distances':d[ix].tolist(),'source_trajectory_sha256':out['raw_trajectory_sha256']}
    out.update(status='ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID',
               reason='SIX_REAL_EULER_OBSERVATIONS_NOT_PHYSICS_CERTIFICATION',
               sigma=sigma,fit_r2=r2,actual_measurement_times=t[ix].tolist(),
               raw_sample_indices=ix,log_distance_at_actual_times=y.tolist(),
               number_of_actual_matched_samples=len(ix),
               actual_fit_evidence_sha256=digest(receipt))
    return out

def compare_on_common_times(a,b):
    """Strictly forbid comparisons of incompatible observation contracts."""
    if a['schema']!=SCHEMA or b['schema']!=SCHEMA: raise ValueError('FIT_SCHEMA_MISMATCH')
    if a['contract_sha256']!=CONTRACT_SHA256 or b['contract_sha256']!=CONTRACT_SHA256: raise ValueError('FIT_CONTRACT_MISMATCH')
    if a['status']!='ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID' or b['status']!='ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID':
        raise ValueError('PRIMARY_FIT_NOT_QUALIFIED')
    if not np.allclose(a['primary_time_grid'],b['primary_time_grid'],rtol=0,atol=1e-12*max(a['primary_time_grid'])):
        raise ValueError('OBSERVATION_CLOCK_MISMATCH')
    for fit in (a,b):
        if not np.allclose(fit['primary_time_grid'],fit['actual_measurement_times'],rtol=0,atol=MATCH_TOL_REL*max(fit['primary_time_grid'])):
            raise ValueError('OBSERVATION_CLOCK_NOT_ACTUALLY_SAMPLED')
    return {'status':'COMMON_REAL_TIME_GRID_MATCH','contract_sha256':CONTRACT_SHA256,
            'time_grid':a['primary_time_grid'],'sigma_difference':float(a['sigma']-b['sigma']),
            'source_receipts':[a['actual_fit_evidence_sha256'],b['actual_fit_evidence_sha256']]}
