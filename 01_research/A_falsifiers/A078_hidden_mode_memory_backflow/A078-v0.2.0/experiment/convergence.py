"""Separate temporal, spatial quadrature and regularization sensitivity scans.
These are REDUCED MODEL checks; they are not a finite-core Euler limit.
"""
from __future__ import annotations
from pathlib import Path
import json
import numpy as np
from .ring_model import exact_match_pair,evolve,energy_components,velocity

def run(out:Path,T=.40):
    out=Path(out);out.mkdir(exist_ok=True,parents=True)
    x,gm,gp,_=exact_match_pair(nseg=32,core=.16)
    tables={}
    for dt in (.04,.02,.01):
        yy=evolve(x,gp,T,dt,nseg=32,core=.16)
        tables.setdefault('temporal',[]).append({'dt':dt,'nseg':32,'core':.16,'T_final':T,'observable':yy[:2].tolist()})
    for n in (16,32,64):
        # Keep physical initial circulations identical across resolutions.
        # If matching deteriorates at low n, record the confound explicitly.
        yy=evolve(x,gp,T,.02,nseg=n,core=.16)
        e=float(np.max(np.abs(velocity(x,gp,n,.16)[:2]-velocity(x,gm,n,.16)[:2])))
        tables.setdefault('spatial',[]).append({'dt':.02,'nseg':n,'core':.16,'T_final':T,'observable':yy[:2].tolist(),
                                                 'matching_error':e})
    for a in (.12,.16,.20):
        yy=evolve(x,gp,T,.02,nseg=32,core=a)
        e=float(np.max(np.abs(velocity(x,gp,32,a)[:2]-velocity(x,gm,32,a)[:2])))
        tables.setdefault('core_sensitivity',[]).append({'dt':.02,'nseg':32,'core':a,'T_final':T,'observable':yy[:2].tolist(),
                                                           'matching_error':e})
    for k in ('temporal','spatial','core_sensitivity'):
        values=[np.asarray(row['observable']).reshape(-1) for row in tables[k]]
        # Compare successive refinements/sensitivity, without conflating axes.
        for i in range(len(values)-1):tables[k][i]['difference_to_next_l2']=float(np.linalg.norm(values[i]-values[i+1]))
    temporal=tables['temporal'];spatial=tables['spatial'];
    time_order=float(np.log2(temporal[0]['difference_to_next_l2']/temporal[1]['difference_to_next_l2'])) if temporal[1]['difference_to_next_l2'] else None
    spatial_ratio=float(spatial[0]['difference_to_next_l2']/spatial[1]['difference_to_next_l2']) if spatial[1]['difference_to_next_l2'] else None
    e0=energy_components(x,gp,.16,32)
    eT=energy_components(evolve(x,gp,T,.02,32,.16),gp,.16,32)
    e_drift=abs(e0['E_total']-eT['E_total'])/max(abs(e0['E_total']),1e-15)
    payload={'schema':'A078-v0.2.0-CONVERGENCE',
         'classification':'finite-core coaxial-ring quadrature screening ONLY',
         'temporal':temporal,'spatial':spatial,'core_sensitivity':tables['core_sensitivity'],
         'temporal_error_reduction_order':time_order,'spatial_error_ratio_16_32_to_32_64':spatial_ratio,
         'energy_surrogate_drift':e_drift,
         'temporal_gate':bool(temporal[-2]['difference_to_next_l2']<1e-6 and time_order is not None and time_order>2.5),
         'spatial_gate':bool(spatial[-2]['difference_to_next_l2']<5e-5 and spatial_ratio is not None and spatial_ratio>1.5),
         'finite_core_euler_gate':'NOT_EVALUATED',
         'physics_convergence_certification':False,
         'note':'Core=0 is singular and is NOT approached with a fixed-strand finite-segment energy surrogate.'}
    (out/'CONVERGENCE.json').write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n',encoding='utf8')
    return payload
