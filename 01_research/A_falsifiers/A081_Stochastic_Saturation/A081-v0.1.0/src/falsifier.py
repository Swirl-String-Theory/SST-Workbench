"""Event-resolved saturation falsifier for conservative closed-filament models.

Research status: MODEL PILOT, not a certified finite-core Euler solution.
Coordinates are nondimensionalized with R_ref=Gamma_ref=1.

Each closed curve has independently conserved prescribed circulation Gamma.
The regularized Biot-Savart kernel is Rosenhead--Moore type; keeping the
smoothing radius fixed is a *model approximation*, not Euler core evolution.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import curve_fit
from scipy.signal import find_peaks


@dataclass(frozen=True)
class Config:
    n: int = 48
    dt: float = 0.012
    t_end: float = 1.2
    core_radius: float = 0.125
    gamma: float = 1.0
    sample_count: int = 25
    holdout_fraction: float = 0.25
    min_events: int = 3
    min_amplitude: float = 0.003
    max_relative_energy_drift: float = 0.02
    max_relative_impulse_drift: float = 0.02
    max_spatial_trace_error: float = 0.05
    max_temporal_trace_error: float = 0.03
    model_delta_aicc: float = 6.0
    minimum_saturation_fraction: float = 0.90


def ring(n: int, radius: float = 1.0, z: float = 0.0):
    q = np.arange(n) * (2 * np.pi / n)
    return np.column_stack((radius * np.cos(q), radius * np.sin(q), np.full(n, z)))


def trefoil(n: int):
    # Standard (p,q)=(2,3) torus knot, with the torus-axis along z.
    s = np.arange(n) * (2 * np.pi / n)
    p, q = 2, 3
    a, b = 1.0, 0.25
    major = a + b * np.cos(q * s)
    return np.column_stack((major * np.cos(p * s), major * np.sin(p * s), b * np.sin(q * s)))


def seed(scenario: str, n: int):
    if scenario == 'ring':
        return [ring(n)], [1.0]
    if scenario == 'trefoil':
        return [trefoil(n)], [1.0]
    if scenario == 'coupled':
        return [trefoil(n), ring(n, radius=0.93, z=0.48)], [1.0, 1.0]
    raise ValueError(f'unknown scenario: {scenario}')


def panels(curves: list[np.ndarray], gammas: list[float]):
    mids, dl, g = [], [], []
    for curve, gamma in zip(curves, gammas):
        d = np.roll(curve, -1, axis=0) - curve
        mids.append(curve + d / 2)
        dl.append(d)
        g.append(np.full(len(curve), gamma))
    return np.vstack(mids), np.vstack(dl), np.concatenate(g)


def velocity(curves, gammas, core_radius):
    mids, dl, g = panels(curves, gammas)
    targets = np.vstack(curves)
    r = targets[:, None, :] - mids[None, :, :]
    inv = (np.einsum('ijk,ijk->ij', r, r) + core_radius**2)**(-1.5)
    vel = (np.cross(dl[None, :, :], r) * (inv * g[None, :])[:, :, None]).sum(axis=1) / (4 * np.pi)
    return np.split(vel, np.cumsum([len(c) for c in curves])[:-1])


def shifted(curves, deriv, mult):
    return [c + mult * d for c, d in zip(curves, deriv)]


def rk4(curves, gammas, core_radius, dt):
    k1 = velocity(curves, gammas, core_radius)
    k2 = velocity(shifted(curves, k1, dt / 2), gammas, core_radius)
    k3 = velocity(shifted(curves, k2, dt / 2), gammas, core_radius)
    k4 = velocity(shifted(curves, k3, dt), gammas, core_radius)
    return [c + dt * (a + 2*b + 2*d + e)/6
            for c,a,b,d,e in zip(curves,k1,k2,k3,k4)]


def length(c):
    return float(np.linalg.norm(np.roll(c, -1, axis=0) - c, axis=1).sum())


def impulse(curves, gammas):
    # I/rho = (1/2) sum Gamma int X cross dX, exact for polygonal loop.
    result = np.zeros(3)
    for c, g in zip(curves, gammas):
        result += g * np.cross(c, np.roll(c, -1, axis=0)).sum(axis=0) / 2
    return result


def regularized_energy(curves, gammas, core_radius):
    # E/rho = sum_i,j Gamma_i Gamma_j / (8*pi) * int int dl_i . dl_j / sqrt(r^2 + a^2)
    mids, dl, g = panels(curves, gammas)
    dist2 = ((mids[:,None,:]-mids[None,:,:])**2).sum(axis=2)
    dot = dl @ dl.T
    return float(np.sum((dot * g[:, None] * g[None, :]) / np.sqrt(dist2 + core_radius**2)) / (8*np.pi))


def closest_distance(c1, c2):
    # Vertex-to-vertex proxy; report as a sampled diagnostic, not true continuous minimum.
    return float(np.sqrt(np.min(((c1[:,None,:]-c2[None,:,:])**2).sum(axis=2))))


def stats(curves, gammas, core_radius, initial_length):
    # Q is an observable, never electric charge. Relative trefoil length change.
    q = (length(curves[0]) - initial_length) / initial_length
    ii = impulse(curves, gammas)
    return {
        'Q': q,
        'length_primary': length(curves[0]),
        'length_secondary': length(curves[1]) if len(curves)>1 else None,
        'E_over_rho': regularized_energy(curves, gammas, core_radius),
        'impulse_x': float(ii[0]), 'impulse_y': float(ii[1]), 'impulse_z': float(ii[2]),
        'min_vertex_distance': closest_distance(*curves) if len(curves)>1 else None,
    }


def simulate(scenario, cfg: Config):
    curves, multipliers = seed(scenario, cfg.n)
    gammas = [x*cfg.gamma for x in multipliers]
    initial_length = length(curves[0])
    steps = max(1, int(round(cfg.t_end/cfg.dt)))
    dt = cfg.t_end/steps
    time_samples = np.linspace(0, cfg.t_end, cfg.sample_count)
    rows = []
    t = 0.0
    def append(time):
        d = stats(curves, gammas, cfg.core_radius, initial_length)
        rows.append({'t': float(time), **d})
    append(t)
    sample_index = 1
    for j in range(steps):
        # Exact sample-time hit: integrate substeps, no interpolation.
        interval_end = (j+1)*dt
        while sample_index < len(time_samples) and time_samples[sample_index] <= interval_end + 1e-12:
            target = float(time_samples[sample_index])
            if target>t:
                curves = rk4(curves, gammas, cfg.core_radius, target-t)
                t = target
            append(t)
            sample_index += 1
        if interval_end > t + 1e-13:
            curves = rk4(curves, gammas, cfg.core_radius, interval_end-t)
            t = interval_end
    assert len(rows) == cfg.sample_count, (len(rows),cfg.sample_count)
    return rows


def model_exponential(t, sat, tau):
    return sat * (-np.expm1(-np.asarray(t) / tau))


def model_linear(t, slope):
    return slope*np.asarray(t)


def model_quadratic(t, a, b):
    t=np.asarray(t)
    return a*t+b*t*t


def score(y, pred, k):
    n = len(y)
    rss = float(np.sum((y-pred)**2))
    # Floors avoid log(0) on noise-free control or constant signal.
    rss=max(rss, 1e-30)
    aic = n*np.log(rss/n) + 2*k
    return {'rss': rss, 'aicc': float(aic + 2*k*(k+1)/(n-k-1)) if n>k+1 else None,
            'rmse': float(np.sqrt(rss/n))}


def fit_models(rows, cfg: Config):
    t=np.array([r['t'] for r in rows]); q=np.array([r['Q'] for r in rows]);
    n_train=max(8, int(round(len(q)*(1-cfg.holdout_fraction))))
    tx, qx = t[:n_train], q[:n_train]
    models={}
    linear_coeff=np.dot(tx,qx)/max(np.dot(tx,tx),1e-30)
    coef_quad=np.linalg.lstsq(np.column_stack((tx,tx*tx)), qx, rcond=None)[0]
    for name, pred, k, params in [
       ('zero',np.zeros_like(t),0,{}),
       ('linear',model_linear(t,linear_coeff),1,{'slope':float(linear_coeff)}),
       ('quadratic',model_quadratic(t,*coef_quad),2,{'a':float(coef_quad[0]),'b':float(coef_quad[1])})]:
        s=score(qx,pred[:n_train],k)
        models[name]={**s,'parameters':params,'holdout_rmse':float(np.sqrt(np.mean((q[n_train:]-pred[n_train:])**2)))}
    try:
        initial_tau=max(cfg.t_end/3,1e-8)
        estimate=q[-1]/max(1-np.exp(-cfg.t_end/initial_tau),1e-8)
        if abs(estimate)<1e-12: estimate=1e-5
        amp_bound=max(50*np.max(np.abs(q)),1e-4)
        params,cov=curve_fit(model_exponential,tx,qx,p0=[estimate,initial_tau],
                      bounds=([-amp_bound, cfg.t_end/100],[amp_bound, 10*cfg.t_end]),
                      maxfev=10000)
        pred=model_exponential(t,*params)
        s=score(qx,pred[:n_train],2)
        models['exponential']={**s,'parameters':{'Q_sat':float(params[0]),'tau':float(params[1]),'t0':0.0},
              'fit_std_err_heuristic': [float(z) for z in np.sqrt(np.maximum(0,np.diag(cov)))],
              'holdout_rmse':float(np.sqrt(np.mean((q[n_train:]-pred[n_train:])**2))),
              'saturation_fraction':float(1-np.exp(-cfg.t_end/params[1]))}
    except (RuntimeError,ValueError) as exc:
        models['exponential']={'fit_error':str(exc)}
    best=min((k for k in models if 'aicc' in models[k] and models[k]['aicc'] is not None),
              key=lambda k:models[k]['aicc'])
    exp=models['exponential']
    competitors=[models[k]['aicc'] for k in ('zero','linear','quadratic')]
    resolved= ('aicc' in exp and exp['aicc'] is not None and
        min(competitors)-exp['aicc'] >= cfg.model_delta_aicc and
        exp['saturation_fraction'] >= cfg.minimum_saturation_fraction and
        exp['holdout_rmse'] < min(models[k]['holdout_rmse'] for k in ('zero','linear','quadratic')) and
        abs(exp['parameters']['Q_sat']) >= cfg.min_amplitude)
    return {'models':models,'best_train_aicc':best,'saturation_supported_statistically':bool(resolved),
            'timespan':float(cfg.t_end),'observable':'Q=(L_primary(t)-L_primary(0))/L_primary(0)',
            'fit_t0':0.0,'train_count':n_train,'test_count':len(q)-n_train}


def conservation(rows):
    e=np.array([r['E_over_rho'] for r in rows]);
    i=np.array([[r['impulse_x'],r['impulse_y'],r['impulse_z']] for r in rows]);
    en=float(np.max(np.abs(e-e[0]))/max(abs(e[0]),1e-20))
    im=float(np.max(np.linalg.norm(i-i[0],axis=1))/max(np.linalg.norm(i[0]),1e-20))
    return {'relative_energy_drift':en,'relative_impulse_drift':im}


def events(rows, cfg):
    distance=np.array([r['min_vertex_distance'] for r in rows if r['min_vertex_distance'] is not None]);
    if len(distance)<3: return {'count':0,'times':[],'method':'no pair'}
    # Strictly interior local minima; no claim of physical contact.
    ix=find_peaks(-distance,prominence=0.03,distance=2)[0]
    return {'count':len(ix),'times':[float(rows[i]['t']) for i in ix],
            'method':'sampled minima of vertex-to-vertex distance; prominence 0.03*R_ref'}


def compare_traces(a,b):
    aa=np.array([r['Q'] for r in a]); bb=np.array([r['Q'] for r in b]);
    peak=max(float(np.max(np.abs(aa))),float(np.max(np.abs(bb))),1e-8)
    return float(np.max(np.abs(aa-bb))/peak)


def write_csv(path, rows):
    with open(path,'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys()));w.writeheader();w.writerows(rows)


def plots(out, outcomes):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(2,1,figsize=(9,8),sharex=True)
    for scenario,p in outcomes.items():
        rows=p['rows']
        t=np.array([r['t'] for r in rows]);q=np.array([r['Q'] for r in rows]);
        axs[0].plot(t,q,marker='.',label=scenario)
        if scenario=='coupled':
            m=p['fit']['models'].get('exponential',{})
            if 'parameters' in m:
                pp=m['parameters'];axs[0].plot(t,model_exponential(t,pp['Q_sat'],pp['tau']),'--',label='coupled exponential fit (train)')
        axs[1].plot(t, [r['E_over_rho'] for r in rows],label=scenario)
    axs[0].set_ylabel('Q = (L(t)-L(0))/L(0) [1]'); axs[0].legend()
    axs[1].set_ylabel('Regularized H / rho [R_ref^3 Gamma_ref^2]'); axs[1].set_xlabel('t [R_ref^2/Gamma_ref]'); axs[1].legend()
    fig.tight_layout();fig.savefig(out/'pilot_diagnostics.png',dpi=160);plt.close(fig)


def synthetic_controls(cfg):
    rng=np.random.default_rng(48329)
    t=np.linspace(0,cfg.t_end,61)
    sat=0.04; tau=0.16*cfg.t_end
    positive=sat*(1-np.exp(-t/tau)) + rng.normal(0,0.00045,len(t));positive[0]=0
    oscillator=0.025*np.sin(5*np.pi*t/cfg.t_end) + rng.normal(0,0.0002,len(t));oscillator[0]=0
    def rows(q): return [{'t':float(x),'Q':float(y)} for x,y in zip(t,q)]
    pos=fit_models(rows(positive),cfg); neg=fit_models(rows(oscillator),cfg)
    return {'synthetic_positive':{'label':'SYNTHETIC ONLY, not SST evidence','fit':pos,'ground_truth':{'Q_sat':sat,'tau':tau}},
            'synthetic_oscillatory_negative':{'label':'SYNTHETIC ONLY, not SST evidence','fit':neg}}


def main():
    pa=argparse.ArgumentParser()
    pa.add_argument('--output',default='SST_Stochastic_Saturation_v0.1.0-outputs/pilot_N96')
    pa.add_argument('--n',type=int,default=96)
    pa.add_argument('--n-fine',type=int,default=144)
    pa.add_argument('--t-end',type=float,default=1.2)
    pa.add_argument('--dt',type=float,default=0.012)
    pa.add_argument('--core-radius',type=float,default=0.125)
    args=pa.parse_args()
    cfg=Config(n=args.n,dt=args.dt,t_end=args.t_end,core_radius=args.core_radius)
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    results={}
    for scenario in ['ring','trefoil','coupled']:
        print(f'Computing {scenario} at N={cfg.n}...',flush=True)
        rows=simulate(scenario,cfg)
        results[scenario]={'rows':rows,'fit':fit_models(rows,cfg),
                           'conservation':conservation(rows),'events':events(rows,cfg)}
        write_csv(out/f'{scenario}_N{cfg.n}.csv',rows)
    print('Computing spatial check...',flush=True)
    fine_cfg=Config(**{**asdict(cfg),'n':args.n_fine})
    finer=simulate('coupled',fine_cfg)
    write_csv(out/f'coupled_N{args.n_fine}.csv',finer)
    print('Computing temporal check...',flush=True)
    half_cfg=Config(**{**asdict(cfg),'dt':args.dt/2})
    half=simulate('coupled',half_cfg)
    write_csv(out/f'coupled_N{cfg.n}_dt_half.csv',half)
    spatial=compare_traces(results['coupled']['rows'],finer)
    temporal=compare_traces(results['coupled']['rows'],half)
    c=results['coupled']
    gates={
      'G0_closed_filaments_and_prescribed_circulation':'PASS_MODEL_DEFINITION',
      'G1_regularized_filament_validation':'MODEL_ONLY_NOT_FULL_EULER',
      'G2_energy': 'PASS' if c['conservation']['relative_energy_drift']<=cfg.max_relative_energy_drift else 'FAIL',
      'G3_impulse':'PASS' if c['conservation']['relative_impulse_drift']<=cfg.max_relative_impulse_drift else 'FAIL',
      'G4_spatial_proxy':'PASS' if spatial<=cfg.max_spatial_trace_error else 'FAIL',
      'G5_temporal_proxy':'PASS' if temporal<=cfg.max_temporal_trace_error else 'FAIL',
      'G6_interaction_repetitions':'PASS' if c['events']['count']>=cfg.min_events else 'NOT_EVALUABLE',
      'G7_saturation_fit':'PASS_STATISTICAL_ONLY' if c['fit']['saturation_supported_statistically'] else 'NOT_SUPPORTED',
      'G8_full_finite_core_Euler':'NOT_RUN'
    }
    all_quality=all(gates[x]=='PASS' for x in ['G2_energy','G3_impulse','G4_spatial_proxy','G5_temporal_proxy'])
    if not all_quality: scientific='INCONCLUSIVE_NUMERICAL_GATES'
    elif gates['G6_interaction_repetitions']!='PASS': scientific='INCONCLUSIVE_INSUFFICIENT_EVENTS'
    elif gates['G7_saturation_fit']=='PASS_STATISTICAL_ONLY': scientific='MODEL_LEVEL_SATURATION_CANDIDATE_NOT_FULL_EULER'
    else: scientific='SATURATION_NOT_SUPPORTED_IN_TESTED_WINDOW'
    summary={
      'title':'SST stochastic-saturation falsifier, v0.1.0 PILOT',
      'status':scientific,
      'claim_under_test':'Dimensionless trefoil-length response Q relaxes as Qsat*(1-exp(-t/tau)).',
      'not_charge':'Q is relative filament length change, NOT electrical charge, circulation or dissipation.',
      'not_Euler':'Rosenhead-Moore fixed-regularization filament model, not certified finite-core Euler dynamics.',
      'unit_convention':{'R_ref':'1 length unit','Gamma_ref':'1 circulation unit','time_unit':'R_ref^2/Gamma_ref'},
      'configuration':asdict(cfg), 'fine_n':args.n_fine,
      'checks':{'spatial_relative_trace_error':spatial,'temporal_relative_trace_error':temporal,
                'higher_resolution_conservation':conservation(finer),'half_dt_conservation':conservation(half)},
      'gates':gates,
      'results':{k:{'fit':v['fit'],'conservation':v['conservation'],'events':v['events'],
                     'final_Q':v['rows'][-1]['Q']} for k,v in results.items()},
      'synthetic_controls':synthetic_controls(cfg),
    }
    plots(out,results)
    (out/'result_ledger.json').write_text(json.dumps(summary,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps({'status':scientific,'gates':gates,'spatial_trace_err':spatial,'temporal_trace_err':temporal,
                      'fit':c['fit']['models']['exponential']},indent=2))


if __name__=='__main__': main()
