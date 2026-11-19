"""Exploratory predictive model competition; never by itself certifies SST."""
from __future__ import annotations
import numpy as np
from scipy.optimize import least_squares


def compare_candidates(t,q,min_samples=16):
    t=np.asarray(t,dtype=float);q=np.asarray(q,dtype=float)
    if len(t)<min_samples or len(q)!=len(t) or not np.all(np.diff(t)>0):
        return {'status':'NOT_EVALUABLE','reason':'INSUFFICIENT_MONOTONIC_TIME_SAMPLES'}
    if not np.isfinite(q).all() or not np.isfinite(t).all():
        return {'status':'NOT_EVALUABLE','reason':'NONFINITE_INPUT'}
    train=max(5,int(.7*len(t)))
    if train>=len(t):return {'status':'NOT_EVALUABLE'}
    tt=t[:train]-t[0]; yy=q[:train]-q[0]
    hold=t[train:]-t[0];target=q[train:]-q[0]
    fits={}
    for degree in (1,2):
        x=np.column_stack([tt**j for j in range(1,degree+1)])
        bet=np.linalg.lstsq(x,yy,rcond=None)[0]
        pred=np.column_stack([hold**j for j in range(1,degree+1)])@bet
        fits['linear' if degree==1 else 'quadratic']={
          'holdout_rmse':float(np.sqrt(np.mean((pred-target)**2))),
          'coefficients':bet.tolist()}
    tmax=float(t[-1]-t[0]);min_tau=max(1e-7,tmax/1000)
    def pred(z,dt):return z[0]*(-np.expm1(-dt/z[1]))
    try:
        slope=(yy[-1]-yy[0])/max(tt[-1]-tt[0],1e-10)
        qscale=max(1e-10,np.max(np.abs(yy)))
        fit=least_squares(lambda z:pred(z,tt)-yy,
            x0=[np.sign(slope or 1)*max(qscale,1e-8),max(tmax,1e-6)],
            bounds=([-100,min_tau],[100,max(1000*tmax,min_tau*1.01)]),max_nfev=1000)
        qsat,tau=map(float,fit.x)
        fits['exponential']={'holdout_rmse':float(np.sqrt(np.mean((pred(fit.x,hold)-target)**2))),
            'Q_sat':qsat,'tau':tau,'observed_horizon_over_tau':tmax/tau,
            'optimization_success':bool(fit.success)}
    except Exception as ex:
        fits['exponential']={'status':'FIT_FAIL','error':repr(ex)}
    scored={k:v['holdout_rmse'] for k,v in fits.items() if 'holdout_rmse' in v}
    return {'status':'EXPLORATORY_ONLY_NOT_FALSIFICATION','models':fits,
        'best_holdout_model':min(scored,key=scored.get) if scored else None,
        'note':'Q is material-curve length, not electric charge; fits only after numerical qualification'}
