"""Explicit diagnostic campaign (not a certified SST Euler or E010 dynamics result)."""
from pathlib import Path
import json
import numpy as np
from .filament_dynamics import run_pair,initial_conditions,velocity_numpy

def run(root:Path,output:Path):
    output.mkdir(parents=True,exist_ok=True)
    specs=[('isolated',0,0),('one_undeformed',1,0),('one_history_deformed',1,.35),
           ('several_undeformed',3,0),('several_history_deformed',3,.35)]
    traces={};series={}
    for label,count,defm in specs:
        result=run_pair(n=32,background=count,deformation=defm,core=.14,dt=.004,steps=12)
        traces[label]=result['trace'];series[label]=result
        np.savez_compressed(output/(label+'.npz'),time=result['time'],trace=result['trace'],
            E_total=result['energy'],E_ring=result['E_ring'],E_background=result['E_background'],
            E_interaction=result['E_interaction'],lengths=result['lengths'])
    # X(0) geometry identical for each matched background-number pair.
    contrasts={}
    for key in ('one','several'):
        a=series[f'{key}_undeformed'];b=series[f'{key}_history_deformed']
        ds=np.linalg.norm(a['trace']-b['trace'],axis=1)
        nbg={'one':1,'several':3}[key]
        aa,gg=initial_conditions(32,nbg,0);bb,_=initial_conditions(32,nbg,.35)
        va=velocity_numpy(aa,gg,.14)[:64];vb=velocity_numpy(bb,gg,.14)[:64]
        contrasts[key]={'initial_observed_geometry_linf':float(np.max(abs(a['trace'][0]-b['trace'][0]))),
            'ring_velocity_mismatch_l2':float(np.linalg.norm(va-vb)/max(np.linalg.norm(va),1e-12)),
            'future_geometry_separation_final':float(ds[-1]),
            'future_geometry_separation_max':float(max(ds)),
            'not_a_matched_position_plus_velocity_control':True}
    convergence=[]
    for n in (24,32,48):
        for dt in (.008,.004):
            rr=run_pair(n=n,background=1,deformation=.35,core=.14,dt=dt,steps=round(.048/dt))
            rr0=rr['energy'][0]
            convergence.append({'N':n,'dt':dt,'T_final':float(rr['time'][-1]),
                'centroid':rr['trace'][-1].tolist(),
                'relative_energy_drift':float(abs(rr['energy'][-1]-rr0)/max(abs(rr0),1e-15)),
                'max_closure_error':rr['closure_error']})
    metrics={'schema':'A078-DEVELOPMENT-PILOT-1','solver':'regularized midpoint filament model',
        'model_is_full_3d_euler':False,'geometry_from_E010':False,
        'units':'dimensionless R0=1, Gamma0=1, rho0=1',
        'scenarios':list(traces),'contrasts':contrasts,'convergence':convergence,
        'null_test_status':'NOT_EVALUABLE_WITHOUT_MATCHED_RING_VELOCITY_AND_ENSEMBLES',
        'independent_confirmation_status':'NOT_EVALUATED'}
    (output/'PILOT_METRICS.json').write_text(json.dumps(metrics,indent=2)+'\n',encoding='utf8')
    return metrics
