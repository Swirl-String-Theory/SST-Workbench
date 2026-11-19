"""History-matched A078 v0.2 reduced ring-control campaign.

The history bit is a real threshold observation of a BACKWARD integrated
observable, NOT the sign of the assigned hidden perturbation. Current observed
radius/z and their first derivatives match independently of the bit.
No claim about actual thermal entropy, hidden-bath relaxation, or work.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from .ring_model import (ring_state,base_circulations,matched_nullspace,
                         velocity,evolve,energy_components,exact_match_pair)


# PREREGISTERED dimensionless model parameters, not SST fitted constants.
NSEG=32
CORE=.16
LAG=.40
T_FINAL=.40
DT=.02
N_PER_SIGN=40
AMP=.16
JITTER=.018
SIGMA_MEAS=.000040
NBINS=24
HALF_WINDOW=.0010
NPERM=499
NBOOT=399
SEED=780200


def jensen_shannon(p,q):
    p=np.asarray(p,float);q=np.asarray(q,float)
    if np.any(p<0) or np.any(q<0) or p.sum()==0 or q.sum()==0:raise ValueError('invalid histogram')
    p=p/p.sum();q=q/q.sum();m=.5*(p+q)
    return float(.5*np.sum(p*np.log(p/m))+.5*np.sum(q*np.log(q/m)))


def hist_js(values,labels,edges):
    values=np.asarray(values,float);labels=np.asarray(labels,int)
    if not np.any(labels==0) or not np.any(labels==1):return float('nan')
    a=np.histogram(values[labels==0],bins=edges)[0].astype(float)+.5
    b=np.histogram(values[labels==1],bins=edges)[0].astype(float)+.5
    return jensen_shannon(a,b)


def analyze(values,labels,edges,seed=SEED,nperm=NPERM,nboot=NBOOT):
    rng=np.random.default_rng(seed)
    values=np.asarray(values,float);labels=np.asarray(labels,int)
    if len(values)!=len(labels) or len(values)<16:raise ValueError('insufficient ensembles')
    observed=hist_js(values,labels,edges)
    null=np.empty(nperm)
    for i in range(nperm):null[i]=hist_js(values,rng.permutation(labels),edges)
    p=(1+int(np.count_nonzero(null>=observed)))/(nperm+1)
    ind0=np.flatnonzero(labels==0);ind1=np.flatnonzero(labels==1)
    bootstrap=[]
    for _ in range(nboot):
        inds=np.concatenate((rng.choice(ind0,len(ind0),replace=True),rng.choice(ind1,len(ind1),replace=True)))
        bootstrap.append(hist_js(values[inds],labels[inds],edges))
    return {'JS_observed':float(observed),'JS_null_median':float(np.median(null)),
            'JS_null_p99':float(np.quantile(null,.99)),
            'permutation_p':float(p),
            'JS_bootstrap_CI95':[float(z) for z in np.quantile(bootstrap,[.025,.975])],
            'permutations':nperm,'bootstrap':nboot,
            'relative_information_status':'REDUCED_MODEL_DIAGNOSTIC_ONLY'}


def run(output_dir:Path,n_per_sign=N_PER_SIGN,seed=SEED,nseg=NSEG,dt=DT,
        T=T_FINAL,lag=LAG,core=CORE):
    output_dir=Path(output_dir);output_dir.mkdir(parents=True,exist_ok=True)
    x=ring_state();g_base=base_circulations()
    a,h,nuisance,rank=matched_nullspace(x,nseg,core)
    rng=np.random.default_rng(seed)
    base_previous=evolve(x,g_base,-lag,dt,nseg,core)[0,1]
    base_future=evolve(x,g_base,T,dt,nseg,core)[0,1]
    edges=np.linspace(base_future-HALF_WINDOW,base_future+HALF_WINDOW,NBINS+1)
    gammas=[];past=[];future=[];observed_future=[];labels=[];actual_signs=[];errors=[]
    for s in (-1,1):
        for _ in range(n_per_sign):
            j=rng.normal(0,JITTER)
            g=g_base.copy();g[2:]+=s*AMP*h+j*nuisance
            if np.min(g[2:])<=0:raise ValueError('circulations must remain positive')
            curr_vel=velocity(x,g,nseg,core)[:2]
            err=float(np.max(abs(curr_vel-velocity(x,g_base,nseg,core)[:2])))
            prev=evolve(x,g,-lag,dt,nseg,core)
            fut=evolve(x,g,T,dt,nseg,core)
            last=float(fut[0,1]);history=float(prev[0,1])
            # M1: previous binary positional measurement at t=-lag.
            labels.append(int(history>=base_previous))
            actual_signs.append(s)
            errors.append(err)
            gammas.append(g)
            past.append(history)
            future.append(last)
            observed_future.append(last+rng.normal(0,SIGMA_MEAS))
    gammas=np.stack(gammas);past=np.asarray(past);future=np.asarray(future)
    observed_future=np.asarray(observed_future);labels=np.asarray(labels,dtype=int)
    stat=analyze(observed_future,labels,edges,seed=seed+1)
    # Fully-identical-hidden-state negative control: the same state yields the
    # same deterministic future; only sensor noise and randomized label remain.
    null_obs=base_future+rng.normal(0,SIGMA_MEAS,len(labels))
    null_labels=np.concatenate((np.zeros(n_per_sign,int),np.ones(n_per_sign,int)))
    nullstat=analyze(null_obs,null_labels,edges,seed=seed+3)
    paired=exact_match_pair(nseg=nseg,core=core)[-1]
    vel_err=float(max(errors));obs_initial_err=0.0
    positives=int(np.sum(labels));negatives=int(len(labels)-positives)
    gate=(vel_err<1e-11 and obs_initial_err<1e-13 and
          positives>=n_per_sign//2 and negatives>=n_per_sign//2 and
          stat['permutation_p']<=.01 and stat['JS_observed']>.03 and
          stat['JS_observed']>stat['JS_null_p99'] and
          nullstat['permutation_p']>.01)
    # Energy ledger for a single representative pair; the interaction is
    # included so a change in E_ring is NOT automatically bath-to-ring work.
    xm,gm,gp,match=exact_match_pair(nseg=nseg,core=core)
    ledger=[]
    for label,g in [('minus',gm),('plus',gp)]:
        initial=energy_components(xm,g,core,nseg)
        final=energy_components(evolve(xm,g,T,dt,nseg,core),g,core,nseg)
        ledger.append({'history':label,'initial':initial,'final':final,
                       'relative_total_energy_drift':abs(final['E_total']-initial['E_total'])/max(abs(initial['E_total']),1e-15),
                       'delta_E_ring':final['E_ring']-initial['E_ring'],
                       'delta_E_background':final['E_background']-initial['E_background'],
                       'delta_E_interaction':final['E_interaction']-initial['E_interaction']})
    metrics={'schema':'A078-MATCHED-HISTORY-v0.2.0','physical_authority':'REGULARIZED_COAXIAL_RING_MODEL_ONLY',
         'units':'dimensionless [R_ref, Gamma_ref, rho_ref], t_ref=R_ref^2/Gamma_ref',
         'nseg':int(nseg),'core':float(core),'T_final':float(T),'dt':float(dt),'lag':float(lag),
         'n_total':len(labels),'n_by_history':[negatives,positives],
         'matching_initial_ring_geometry_inf':obs_initial_err,
         'matching_initial_ring_velocity_inf':vel_err,
         'matching_tolerance_geometry':1e-13,'matching_tolerance_velocity':1e-11,
         'initial_nullspace':match,'history_threshold':float(base_previous),
         'observation':'z of first ring at t=T; noisy with specified Gaussian sensor error',
         'measurement_noise_sigma_dimensionless':SIGMA_MEAS,'histogram_bins':NBINS,
         'histogram_edges':[float(edges[0]),float(edges[-1])],
         'statistic':stat,'identical_hidden_negative_control':nullstat,
         'screening_pass':bool(gate),'screening_criterion':'strict match + sample balance + p<=0.01 + JSD>0.03 and above null p99; identical-hidden p>0.01',
         'energy_surrogate':ledger,
         'interpretation':'The history-selected difference is generated by different conserved hidden circulations. It is NOT demonstrated bath-induced energy backflow, viscosity-free thermal work, or full Euler memory.'}
    (output_dir/'MATCHED_HISTORY_METRICS.json').write_text(json.dumps(metrics,indent=2,sort_keys=True)+'\n',encoding='utf8')
    np.savez_compressed(output_dir/'MATCHED_HISTORY_RAW.npz',past_z=past,future_z=future,
        observed_future_z=observed_future,history_bits=labels,hidden_signs=np.asarray(actual_signs),
        background_circulations=gammas,state_t0=x,observed_velocity_t0=velocity(x,g_base,nseg,core)[:2],
        histogram_edges=edges)
    return metrics
