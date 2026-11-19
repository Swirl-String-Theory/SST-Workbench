"""A082 v0.2.0: source-locked A075 full-field Euler RK4 numerical campaigns.

A sampled centreline is a passive marker, NOT a verified material vortex-core tube.
Spatial/temporal convergence is a numerical screen, never physical core certification.
"""
from __future__ import annotations
import hashlib
import math
from pathlib import Path
import numpy as np
from euler_v0_4_0.adapters import Adapter, check_source

PINNED_CORE = 77/500
PINNED_BOX = 10.0


def n_required(*, core: float = PINNED_CORE, box: float = PINNED_BOX, effective_points: float = 4.0) -> int:
    raw = math.ceil(1.5 * box * effective_points / core)  # 2/3 de-alias cutoff
    return raw + raw % 2


def estimated_memory_gib(n: int, safety: float = 1.35) -> float:
    return 960 * safety * (n**3) / (2**30)  # Euler Generator v0.4.0 heuristic, not measured


def _geometry(x: np.ndarray, core: float) -> dict:
    x = np.asarray(x, dtype=np.float64)
    ds = np.linalg.norm(np.roll(x, -1, axis=0)-x, axis=1)
    rad = np.linalg.norm(x-x.mean(axis=0), axis=1)
    tangent = (np.roll(x,-1,axis=0)-np.roll(x,1,axis=0))
    norm = np.maximum(np.linalg.norm(tangent,axis=1),1e-25)
    T = tangent/norm[:,None]
    dT = np.roll(T,-1,axis=0)-np.roll(T,1,axis=0)
    kappa=np.linalg.norm(dT,axis=1)/np.maximum(np.roll(ds,1)+ds,1e-25)
    return {'length_code':float(ds.sum()),'segment_cv':float(ds.std()/max(ds.mean(),1e-25)),
            'segment_max_code':float(ds.max()),'radial_rms_code':float(np.sqrt(np.mean(rad**2))),
            'curvature_rms_code_inv':float(np.sqrt(np.mean(kappa**2))),
            'core_radius_code':float(core)}


def _nonrigid_displacement(x0: np.ndarray, x1: np.ndarray) -> float:
    a=x0-x0.mean(0);b=x1-x1.mean(0)
    u, _, vt=np.linalg.svd(a.T@b)
    diag=np.eye(3);diag[2,2]=np.linalg.det(u@vt)
    rot=u@diag@vt
    return float(np.sqrt(np.mean(np.sum((a@rot-b)**2,axis=1))))


def rk4_step(p: Adapter, u: np.ndarray, x: np.ndarray, dt: float) -> tuple[np.ndarray,np.ndarray]:
    k1=p.rhs(u);v1=p.interp(u,x)
    u2=p.proj(u+dt*.5*k1);x2=x+dt*.5*v1
    k2=p.rhs(u2);v2=p.interp(u2,x2)
    u3=p.proj(u+dt*.5*k2);x3=x+dt*.5*v2
    k3=p.rhs(u3);v3=p.interp(u3,x3)
    u4=p.proj(u+dt*k3);x4=x+dt*v3
    k4=p.rhs(u4);v4=p.interp(u4,x4)
    return p.proj(u+dt*(k1+2*k2+2*k3+k4)/6), x+dt*(v1+2*v2+2*v3+v4)/6


def run_case(root: str|Path, *, n: int, dt: float, final_time: float,
             core_factor: float=1.0, box_factor: float=1.0, markers: int=64,
             max_memory_gib: float=8.0, length_unit_m: float=1e-15,
             velocity_unit_m_s: float=1.09384563e6,
             perturbation: float=0.0, perturb_seed: int=2070, include_fields: bool=False):
    if n<16 or n%2 or dt<=0 or final_time<=0 or markers<8 or core_factor<=0 or box_factor<=0:
        raise ValueError('Invalid case parameters')
    if length_unit_m<=0 or velocity_unit_m_s<=0: raise ValueError('Invalid SI mapping')
    estimate=estimated_memory_gib(n)
    if estimate > max_memory_gib:
        raise MemoryError(f'MEMORY_PREFLIGHT_BLOCKED n={n}, estimated {estimate:.2f} GiB exceeds cap {max_memory_gib:.2f} GiB')
    root=Path(root).resolve();source=check_source('a075',root)
    provider=Adapter('a075',root,n,a075_geometry='ruban',a075_core=0.42,
                     core_factor=core_factor,box_length=PINNED_BOX*box_factor)
    u=np.array(provider.initial_hat,copy=True)
    if perturbation:
        # Pinned Gaussian spectral perturbation in the divergence-free subspace.
        rng=np.random.default_rng(perturb_seed)
        physical=rng.standard_normal((n,n,n,3));hat=provider.proj(provider.sim.fft(physical))
        scale=np.linalg.norm(u)*perturbation/max(np.linalg.norm(hat),1e-30)
        u=provider.proj(u+scale*hat)
    curve=np.asarray(provider.marker_curve,dtype=float)
    indices=np.floor(np.arange(markers)*len(curve)/markers).astype(int)
    x0=curve[indices].copy();x=x0.copy()
    steps=int(math.ceil(final_time/dt)); actual_dt=float(final_time)/steps
    di=provider.diagnostics(u)
    history=[]
    for idx in range(steps):
        u,x=rk4_step(provider,u,x,actual_dt)
        # Intermediate fields are not stored; preserve diagnostics at matched physical times.
        if idx==steps-1 or idx==0 or (idx+1)%max(1,steps//5)==0:
            d=provider.diagnostics(u)
            history.append({'time_code':actual_dt*(idx+1),
                            'relative_energy_drift':abs(d['energy']-di['energy'])/max(abs(di['energy']),1e-30),
                            'helicity_code':d['helicity'],'divergence_Linf_code':d['divergence_Linf']})
    df=provider.diagnostics(u)
    g0=_geometry(x0,0.42*core_factor);g1=_geometry(x,0.42*core_factor)
    metrics={
        'schema':'SST-A082-EULER-CASE-2', 'provider':'A075:experiment.euler3d',
        'source_hashes':source,'ruban_seed_sha256':provider.seed_sha,
        'actual_backend':'numpy-scipy-fft-fp64', 'executed':True,
        'n':n,'box_code':provider.L,'core_code':0.42*core_factor,
        'effective_core_points':(0.42*core_factor*n/provider.L)*2/3,
        'small_radius_effective_points':PINNED_CORE*n/provider.L*2/3,
        'n_required_small_radius_four_effective_points':n_required(box=provider.L),
        'dt_requested_code':dt,'dt_actual_code':actual_dt,
        'steps':steps,'t_final_code':final_time,
        't_final_s':final_time*length_unit_m/velocity_unit_m_s,
        'length_unit_m':length_unit_m,'velocity_unit_m_s':velocity_unit_m_s,
        'energy_initial_code':di['energy'],'energy_final_code':df['energy'],
        'energy_relative_drift':abs(df['energy']-di['energy'])/max(abs(di['energy']),1e-30),
        'helicity_initial_code':di['helicity'],'helicity_final_code':df['helicity'],
        'helicity_relative_drift':abs(df['helicity']-di['helicity'])/max(abs(di['helicity']),1e-30),
        'divergence_Linf_final_code':df['divergence_Linf'],
        'enstrophy_final_code':df['enstrophy'],
        'curve_initial':g0,'curve_final':g1,
        'relative_length_change':(g1['length_code']-g0['length_code'])/g0['length_code'],
        'nonrigid_rms_code':_nonrigid_displacement(x0,x),
        'centroid_translation_code':float(np.linalg.norm(x.mean(0)-x0.mean(0))),
        'marker_validity':'PASSIVE_CENTRELINE_ONLY_NOT_MATERIAL_VORTEX_TUBE',
        'volume_circulation_core_materiality':'NOT_EVALUATED',
        'regularization_convergence':'NOT_ESTABLISHED',
        'final_state_sha256':hashlib.sha256(np.ascontiguousarray(u).tobytes()).hexdigest(),
        'marker_initial_code':x0.tolist(),'marker_final_code':x.tolist(),
        'history':history,
        'memory_estimate_gib':estimate,
        'source_case':'RUBAN_PINNED_NO_SYNTHETIC_FALLBACK',
    }
    return (metrics,u) if include_fields else metrics


def _pos_delta(a:dict,b:dict) -> float:
    x=np.asarray(a['marker_final_code']);y=np.asarray(b['marker_final_code'])
    if x.shape!=y.shape:return float('nan')
    return float(np.sqrt(np.mean(np.sum((x-y)**2,axis=1)))/PINNED_CORE)


def evaluate_ladder(results: list[dict],kind: str) -> dict:
    if len(results)<3:return {'status':'INCOMPLETE','reason':'Requires three independent runs at fixed final physical time'}
    if len({round(r['t_final_code'],14) for r in results})!=1:
        return {'status':'INVALID','reason':'Final physical times differ'}
    e01=_pos_delta(results[0],results[1]);e12=_pos_delta(results[1],results[2])
    ratio=e12/max(e01,1e-30)
    return {'status':'DIAGNOSTIC_ONLY', 'kind':kind,
            'coarse_middle_marker_delta_over_0.154':e01,
            'middle_fine_marker_delta_over_0.154':e12,
            'refinement_ratio':ratio,
            'exploratory_contract_met':bool(e12<.02 and ratio<.75),
            'finest_effective_core_points':results[-1]['small_radius_effective_points'],
            'all_meet_four_effective_points':all(r['small_radius_effective_points']>=4 for r in results),
            'not_certified':'Passive markers, finite-core materiality and full spectral convergence unproved'}


def campaign(root:str|Path, cfg:dict, profile:str='smoke') -> dict:
    source=check_source('a075',Path(root).resolve())
    params=cfg['euler_campaign'];level=params['profiles'][profile]
    nspace=level['n_spatial']; nbase=level['n_temporal'];tf=level['t_final_code'];dt=level['dt_code']
    cap=float(params['max_memory_gib'])
    common=dict(root=root,final_time=tf,markers=int(params['markers']),max_memory_gib=cap,
                length_unit_m=float(params['length_unit_m']),velocity_unit_m_s=float(params['velocity_unit_m_s']))
    runs={}; failures={}
    studylist=[('spatial',[(f'n{n}',dict(n=n,dt=dt)) for n in nspace]),
               ('temporal',[(f'dt_{f}',dict(n=nbase,dt=dt*f)) for f in (1.0,.5,.25)]),
               ('core_sensitivity',[(f'core_{f}',dict(n=nbase,dt=dt,core_factor=f)) for f in (.8,1.0,1.2)]),
               ('perturbation',[(f'eps_{f}',dict(n=nbase,dt=dt,perturbation=f,perturb_seed=2070)) for f in (0.0,.005,.02)])]
    for group,jobs in studylist:
        run_group=[]
        for label,extra in jobs:
            try:run_group.append(run_case(**common,**extra))
            except Exception as exc:failures[f'{group}/{label}']=f'{type(exc).__name__}: {exc}'
        runs[group]=run_group
    return {'schema':'SST-A082-EULER-CAMPAIGN-2','source_hashes':source,'profile':profile,
            'study_results':runs,'errors':failures,
            'spatial_screen':evaluate_ladder(runs['spatial'],'spatial'),
            'temporal_screen':evaluate_ladder(runs['temporal'],'temporal'),
            'overall':'NUMERICAL_DIAGNOSTIC_ONLY_NOT_FINITE_CORE_CERTIFICATION'}
