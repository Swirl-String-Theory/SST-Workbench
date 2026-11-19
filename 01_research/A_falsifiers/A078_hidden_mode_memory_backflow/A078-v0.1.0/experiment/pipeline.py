"""A078 fail-closed scientific gate pipeline; Framework v1.1.0 remains the runner."""
from __future__ import annotations
from pathlib import Path
import hashlib,json
import numpy as np
from .pilot import run as run_pilot
from .e010_seed import get_seed

def _hash(p:Path):return hashlib.sha256(p.read_bytes()).hexdigest()

def run_scientific_pipeline(root:Path,cfg:dict,ledger,mode:str)->dict:
    p=cfg['project'];out=root/f"{p['name']}_{p['version']}-outputs"
    sd=out/'science';sd.mkdir(parents=True,exist_ok=True)
    ledger.record('G0','PASS',reason='Frozen local 1.1.0 instance protocol and embedded runtime were verified by runner',metrics={'mode':mode})
    atlas={'status':'UNRESOLVED','reason':'E010 source not inspected'}
    try:
        seed=get_seed(root,cfg,identity=None,allow_research=False)
        rec=seed['record']
        geometries=seed['arrays']; digest=hashlib.sha256()
        for x in geometries:digest.update(np.asarray(x,dtype='<f8').tobytes())
        atlas={'status':'AVAILABLE_INTAKE_ONLY','atlas_id':seed['id'],'index_sha256':seed['index_sha256'],
            'geometry_sha256_ordered_f64_local':digest.hexdigest(),
            'record_geometry_sha256':rec.get('geometry_sha256'),
            'research_only':seed['research_only'],'admitted_dynamics':False,
            'source_path':seed['source_path'],'component_count':len(geometries),
            'point_counts':[len(x) for x in geometries]}
    except Exception as e:
        atlas={'status':'BLOCKED','reason':f'{type(e).__name__}: {e}',
              'read_only_required':True,'no_analytic_substitution':True}
    (sd/'E010_INTAKE.json').write_text(json.dumps(atlas,sort_keys=True,indent=2)+'\n',encoding='utf8')
    pilot=run_pilot(root,sd/'analytic_control')
    cv=pilot['convergence'];eps=1e-12
    # Only algebraic / numerical screening, not Euler stability or convergence.
    g2ok=all(np.isfinite(v['relative_energy_drift']) and v['relative_energy_drift']<1e-3
             and v['max_closure_error']<eps for v in cv)
    conditions={
        'G1':lambda:{'status':'PASS' if atlas['status']=='AVAILABLE_INTAKE_ONLY' else 'UNRESOLVED',
             'metrics':{k:v for k,v in atlas.items() if k not in {'source_path'}},
             'reason':'E010 source geometry loaded read-only; not dynamically admitted' if atlas['status']=='AVAILABLE_INTAKE_ONLY' else atlas['reason']},
        'G2':lambda:{'status':'PASS' if g2ok else 'FAIL',
             'metrics':{'pilot_source':'ANALYTIC_NOT_E010','max_energy_drift':max(x['relative_energy_drift'] for x in cv),
                        'energy_decomposition_closure':max(x['max_closure_error'] for x in cv)},
             'reason':'Reduced filament algebraic screening only. Not finite-core or full Euler convergence.'},
        'G3':lambda:{'status':'UNRESOLVED',
             'metrics':{'observable_position_matching':'EXACT_AT_T0',
                        'velocity_matching':'NOT_ACHIEVED',
                        'pilot_contrast':pilot['contrasts']},
             'reason':'History contrasts confounded by unresolved instantaneous ring velocities; ensemble JSD is not estimable.'},
        'G4':lambda:{'status':'UNRESOLVED','reason':'No held-out independent geometry/provider family.'},
        'G5':lambda:{'status':'UNRESOLVED','reason':'Native dynamic integration and spatial/time/finite-core convergence not certified.'},
        'G7':lambda:{'status':'UNRESOLVED','reason':'Only one source group, analytic pilot is not independent E010 source.'},
        'G8':lambda:{'status':'UNRESOLVED','reason':'Reduced regularized filament method is not certified three-dimensional Euler dynamics.'},
    }
    ledger.run_evaluators(conditions)
    return {'schema':'A078-PIPELINE-1','pilot_metric_path':'science/analytic_control/PILOT_METRICS.json',
            'atlas_intake_path':'science/E010_INTAKE.json',
            'science_status':'DEVELOPMENT_ONLY_UNRESOLVED',
            'note':'No Euler stability, Markov-null rejection, energy-work extraction or local-time conclusion.'}
