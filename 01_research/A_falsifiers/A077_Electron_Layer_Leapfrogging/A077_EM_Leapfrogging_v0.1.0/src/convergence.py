"""Optional exploratory sensitivity checks; no convergence PASS inferred."""
import json, sys
from dataclasses import replace
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from emlf import Config,run_pair

out=Path(sys.argv[1]) if len(sys.argv)>1 else Path('outputs')
out.mkdir(parents=True,exist_ok=True)
base=Config(**json.loads(Path('config.json').read_text()))
settings=[('base',base),
          ('images_1',replace(base,image_layers=1)),
          ('images_3',replace(base,image_layers=3)),
          ('n_48',replace(base,n_per_helix=48)),
          ('dt_half',replace(base,dt=base.dt/2,steps=base.steps*2))]
results={}
for label,cfg in settings:
    x, trace = run_pair(cfg,cfg.shift_fraction)
    results[label]={'radius_mean_1':trace[-1]['radius_mean_1'],
                    'radius_mean_2':trace[-1]['radius_mean_2'],
                    'phase_diff':trace[-1]['phase_diff'],
                    'n':cfg.n_per_helix,'image_layers':cfg.image_layers,
                    'dt':cfg.dt,'t_final':trace[-1]['t']}
ref=results['base']
for name,res in results.items():
    res['max_abs_difference_from_base']=max(abs(res[k]-ref[k]) for k in
         ['radius_mean_1','radius_mean_2','phase_diff'])
(out/'sensitivity.json').write_text(json.dumps({'status':'EXPLORATORY_NOT_CONVERGED',
     'note':'Image truncation is a finite-domain modeling choice, not only numerical quadrature. Full convergence cannot be certified from this scan.',
     'results':results},indent=2)+'\n')
print(json.dumps(results,indent=2))
