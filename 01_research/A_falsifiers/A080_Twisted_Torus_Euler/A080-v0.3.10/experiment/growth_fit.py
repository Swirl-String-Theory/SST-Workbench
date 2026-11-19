"""A080-v0.3.6: preregisterable physical-time growth-rate measurement.

Samples paired-trajectory log separation on a constant grid in *physical time*
(in [0.25T, 0.80T]), not on whatever adaptive timesteps the integrator emitted.
Interpolation is a measurement operator, not extra independent science samples.
Sparse trajectories remain DIAGNOSTIC_ONLY and return sigma=None. Original
physical-time/distance traces are never replaced.
"""
from __future__ import annotations
import hashlib
import json
import math
import numpy as np

SCHEMA='A080-GROWTH-FIT-2'
WINDOW=(0.25,0.80)
N_FIT_POINTS=12
MIN_RAW_IN_WINDOW=6
MAX_RAW_GAP_T=0.15
GRID_FRACTIONS=tuple(float(x) for x in np.linspace(*WINDOW,N_FIT_POINTS))
CONTRACT={'schema':SCHEMA,'window_fraction':list(WINDOW),'grid_fractions':list(GRID_FRACTIONS),
          'interpolation':'piecewise_linear_on_log_distance',
          'minimum_actual_in_window':MIN_RAW_IN_WINDOW,
          'maximum_raw_gap_fraction_of_T':MAX_RAW_GAP_T,
          'interpolated_samples_are_not_independent':True}
CONTRACT_SHA256=hashlib.sha256(json.dumps(CONTRACT,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def _ols(x,y):
    # Fit in centered coordinates to reduce cancellation for extremely small slopes.
    xc=x-x.mean();yc=y-y.mean()
    den=np.dot(xc,xc)
    if den<=0 or not np.isfinite(den):return None,None
    slope=float(np.dot(xc,yc)/den)
    residual=yc-slope*xc
    var=float(np.dot(yc,yc))
    r2=float(1.-np.dot(residual,residual)/var) if var>1.e-20 else None
    return slope,r2


def legacy_fit_growth(times,distances,window=WINDOW):
    """Unchanged legacy step-sampled slope, for provenance only."""
    t=np.asarray(times,dtype=np.float64);d=np.asarray(distances,dtype=np.float64)
    if len(t)<5 or t.ndim!=1 or d.shape!=t.shape or not np.all(np.isfinite(t)) or not np.all(np.isfinite(d)) or np.any(d<=0):
        return {'sigma':None,'fit_r2':None}
    lo=t[0]+window[0]*(t[-1]-t[0]);hi=t[0]+window[1]*(t[-1]-t[0]);sel=(t>=lo)&(t<=hi)
    if sel.sum()<3:return {'sigma':None,'fit_r2':None}
    x=t[sel];y=np.log(d[sel]/d[0]);s,r2=_ols(x,y)
    return {'sigma':s,'fit_r2':r2}


def fit_growth(times,distances,window=WINDOW,*,t_end=None):
    """Fixed-observation-clock slope, measured with transparent interpolation.

    Validity requires >=6 original observations strictly inside the window
    (boundaries included) and no time gap across it exceeding 15% of T.
    All fit points are spaced at predetermined physical times; raw timesteps
    can vary without changing the measurement x-coordinates.

    sigma is None if insufficiently sampled; the separately labeled
    sigma_sparse_diagnostic is retained to aid legacy comparison only.
    """
    out={'schema':SCHEMA,'contract_sha256':CONTRACT_SHA256,
         'status':'UNQUALIFIED','sigma':None,'fit_r2':None,
         'sigma_sparse_diagnostic':None,'fit_r2_sparse_diagnostic':None,
         'time_grid':None,'normalized_time_grid':list(GRID_FRACTIONS),
         'log_distance_on_grid':None,'actual_points_in_window':0,
         'interpolated_points':N_FIT_POINTS,'max_support_gap_over_T':None,
         'interpolated_samples_are_not_independent':True,
         'legacy_step_fit':legacy_fit_growth(times,distances,window)}
    t=np.asarray(times,dtype=np.float64);d=np.asarray(distances,dtype=np.float64)
    if t.ndim!=1 or d.ndim!=1 or len(t)!=len(d) or len(t)<3:
        out['reason']='INVALID_SHAPE_OR_LENGTH';return out
    if not np.all(np.isfinite(t)) or not np.all(np.isfinite(d)) or np.any(d<=0) or not np.all(np.diff(t)>0):
        out['reason']='NONFINITE_NONPOSITIVE_OR_NONMONOTONE';return out
    if tuple(map(float,window))!=WINDOW:
        out['reason']='NONCANONICAL_WINDOW';return out
    T=float(t_end) if t_end is not None else float(t[-1]-t[0])
    if not math.isfinite(T) or T<=0:
        out['reason']='INVALID_FINAL_TIME';return out
    if abs((t[-1]-t[0])-T)>1.e-9*max(T,1.e-12):
        out['reason']='INCOMPLETE_PHYSICAL_FINAL_TIME';return out
    grid=t[0]+T*np.asarray(GRID_FRACTIONS)
    a,b=grid[0],grid[-1]
    if a<t[0] or b>t[-1]+1e-13:
        out['reason']='OBSERVATION_OUT_OF_RANGE';return out
    original=(t>=a-1e-12*T)&(t<=b+1e-12*T)
    observed=int(np.count_nonzero(original))
    bracket=(t>=t[max(0,np.searchsorted(t,a,side='right')-1)])&(t<=t[min(len(t)-1,np.searchsorted(t,b,side='left'))])
    max_gap=float(np.max(np.diff(t[bracket]))/T) if int(bracket.sum())>=2 else float('inf')
    # Use log(d/d0); fitting a logarithmic ratio removes the intercept dependence
    # on epsilon without assuming exponential dynamics.
    y_raw=np.log(d/d[0])
    y=np.interp(grid,t,y_raw)
    sigma,r2=_ols(grid,y)
    out.update(time_grid=grid.tolist(),log_distance_on_grid=y.tolist(),
               actual_points_in_window=observed,max_support_gap_over_T=max_gap,
               sigma_sparse_diagnostic=sigma,fit_r2_sparse_diagnostic=r2)
    if observed<MIN_RAW_IN_WINDOW:
        out['reason']='INSUFFICIENT_ACTUAL_OBSERVATIONS';return out
    if max_gap>MAX_RAW_GAP_T+1e-12:
        out['reason']='RAW_GAP_TOO_LARGE';return out
    if sigma is None or not math.isfinite(sigma):
        out['reason']='ILL_CONDITIONED_LINEAR_FIT';return out
    out.update(status='FIXED_GRID_DIAGNOSTIC_VALID',reason='ENOUGH_RAW_SUPPORT_NOT_PHYSICAL_CERTIFICATION',
               sigma=sigma,fit_r2=r2)
    return out
