"""Scenario matrix, resolution gates, and model-evidence aggregation.

All values below are numerical model units as exposed by the pinned generator;
no mapping to SI physical time/length is asserted by A081.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict, replace
import math
import numpy as np

VERSION='v0.2.4'
PREFIX='A081_Stochastic_Saturation'
RUBAN_MINOR_RADIUS=0.154
SPECTRAL_FRACTION=2.0/3.0

@dataclass(frozen=True)
class Scenario:
    id: str
    family: str
    grid: int
    final_time: float
    dt: float
    markers: int
    core: float
    box_length: float
    seed: int = 77075

    def to_dict(self):
        d=asdict(self)
        d['steps']=round(self.final_time/self.dt)
        d['samples']=d['steps']+1
        d['nominal_core_cells']=self.grid*RUBAN_MINOR_RADIUS/self.box_length
        d['retained_spectral_core_cells']=d['nominal_core_cells']*SPECTRAL_FRACTION
        return d


def scenarios(profile: str):
    """Default smoke is inexpensive and intentionally under-resolved.

    'convergence' is engineering-only, 'qualification' requires significant
    GPU memory and still cannot establish material-vortex physics.
    """
    if profile=='smoke':
        return [Scenario('smoke_032','smoke',32,0.02,0.002,64,0.42,10.)]
    if profile=='convergence':
        ref=Scenario('spatial_096','spatial',96,0.06,0.002,64,0.42,10.)
        ns=(64,96,128)
        nt=(0.003,0.002,0.001)
        nc=(0.35,0.42,0.49)
        nb=(9.,10.,11.)
    elif profile=='qualification':
        ref=Scenario('spatial_448','spatial',448,0.06,0.002,128,0.42,10.)
        ns=(416,448,512)
        nt=(0.003,0.002,0.001)
        nc=(0.35,0.42,0.49)
        nb=(9.,10.,11.)
    else:
        raise ValueError('UNKNOWN_PROFILE '+profile)
    allruns=[]
    for n in ns:allruns.append(replace(ref,id=f'spatial_{n:03d}',grid=n,family='spatial'))
    for dt in nt:
        if dt==ref.dt:continue
        allruns.append(replace(ref,id=f'temporal_{round(dt*1e6):04d}us',family='temporal',dt=dt))
    for core in nc:
        if core==ref.core:continue
        allruns.append(replace(ref,id=f'core_{round(core*1000):03d}',family='core',core=core))
    for box in nb:
        if box==ref.box_length:continue
        allruns.append(replace(ref,id=f'box_{round(box):02d}',family='box',box_length=box))
    for r in allruns:
        if not math.isclose(r.final_time/r.dt,round(r.final_time/r.dt),abs_tol=1e-10):
            raise ValueError('NON_INTEGRAL_TIME_GRID '+r.id)
    return allruns


def _sample_q_at(t, q, evaluation_times):
    if not math.isclose(float(t[0]),0.,abs_tol=1e-12):raise ValueError('NONZERO_TIME_ORIGIN')
    if np.max(np.diff(t))<=0 or np.any(np.diff(t)<=0):raise ValueError('BAD_TIME_AXIS')
    if not math.isclose(float(t[-1]),float(evaluation_times[-1]),rel_tol=1e-9,abs_tol=1e-10):
        raise ValueError('UNEQUAL_PHYSICAL_END_TIME')
    return np.interp(evaluation_times,t,q)


def relative_observable_error(x, y):
    """Stable comparison for near-zero Q: report absolute AND normalized errors."""
    if x.shape!=y.shape:raise ValueError('MISMATCHED_OBSERVABLE_SAMPLES')
    abs_err=float(np.max(np.abs(x-y)))
    scale=max(float(np.max(np.abs(x))),float(np.max(np.abs(y))),1e-12)
    return {'max_absolute_q_difference':abs_err,'relative_to_q_dynamic_range':abs_err/scale}


def convergence_summary(records, *, threshold=0.05, minimum_samples=16):
    """For backend-specific records: {scenario_id: {scenario:...,trace:...}}.

    Spatial and temporal convergence are **separate** three-rung screens.
    Three levels alone do not show an asymptotic order or materiality.
    """
    out={'status':'NOT_EVALUATED','spatial':{'status':'NOT_EXECUTED'},
         'temporal':{'status':'NOT_EXECUTED'},'core':{'status':'NOT_EXECUTED'},
         'box':{'status':'NOT_EXECUTED'},'qualifications':{}}
    if not records:return out
    def available_family(fam):
        return [(entry['scenario'],entry['trace']) for entry in records.values()
                if entry['scenario'].family==fam or
                (entry['scenario'].family=='spatial' and fam in ('temporal','core','box') and entry['scenario'].id.endswith('_448')
                 and entry['scenario'].grid==448) or
                (entry['scenario'].family=='spatial' and fam in ('temporal','core','box') and entry['scenario'].id.endswith('_096')
                 and entry['scenario'].grid==96)]
    for family in ['spatial','temporal','core','box']:
        entries=available_family(family)
        key={'spatial':lambda t:t[0].grid, 'temporal':lambda t:t[0].dt,
             'core':lambda t:t[0].core,'box':lambda t:t[0].box_length}[family]
        unique={key(v):v for v in entries}
        if len(unique)<3:
            out[family]={'status':'NOT_EVALUABLE','reason':'REQUIRES_THREE_DISTINCT_LEVELS',
                         'levels_present':list(sorted(unique))};continue
        ordered=sorted(unique.items(),key=lambda x:x[0])
        reference_times=ordered[0][1][1]['t']
        # Compare pairwise on a common explicit time grid, with the same final time.
        finest_times=np.linspace(0,ordered[0][1][0].final_time,101)
        data=[]
        for key_val,(sc,trace) in ordered:
            if len(trace['t'])<minimum_samples:
                data=[];break
            data.append((key_val,_sample_q_at(trace['t'],trace['q'],finest_times)))
        if not data:
            out[family]={'status':'NOT_EVALUABLE','reason':'INSUFFICIENT_SAMPLES_OR_TIME_MISMATCH'}
            continue
        e01=relative_observable_error(data[0][1],data[1][1]);e12=relative_observable_error(data[1][1],data[2][1])
        # Spatial: keys ascend coarse->fine, so e12 is the refined pair.
        # Temporal: keys ascend fine->coarse (dt), so e01 is the refined pair.
        # The v0.2.3 gate incorrectly used the spatial ordering for dt and
        # therefore inverted the temporal trend test on valid time ladders.
        if family=='temporal':
            refined,coarser=e01,e12
            refinement_order='ascending_dt_fine_to_coarse'
            evaluated_pair='first_pair'
        else:
            refined,coarser=e12,e01
            refinement_order='ascending_grid_coarse_to_fine' if family=='spatial' else 'parameter_sensitivity_only'
            evaluated_pair='last_pair' if family=='spatial' else 'not_a_convergence_gate'
        screen=(refined['relative_to_q_dynamic_range']<=threshold
                and refined['max_absolute_q_difference']<=coarser['max_absolute_q_difference'])
        # Core/box are model sensitivity, NOT convergence with monotonic grid refinement.
        if family in ('core','box'):
            status='SENSITIVITY_RECORDED'
        elif family=='spatial':
            # Require each candidate grid >=4 retained-spectral samples per Ruban minor radius.
            resolved=all(x[1][0].to_dict()['retained_spectral_core_cells']>=4 for x in ordered)
            status=('SCREEN_PASS' if screen and resolved else
                    'NOT_RESOLVED' if not resolved else 'SCREEN_FAIL')
        else:
            status='SCREEN_PASS' if screen else 'SCREEN_FAIL'
        out[family]={'status':status,'levels':list(sorted(unique)),
          'first_pair':e01,'last_pair':e12,'criterion_relative':threshold,
          'refinement_order':refinement_order,'evaluated_pair':evaluated_pair,
          'note':'Q convergence only; geometry and vorticity materiality remain unverified'}
    out['qualifications']['material_vorticity']='NOT_EXECUTED'
    out['status']='ENGINEERING_SCREEN_ONLY'
    return out
