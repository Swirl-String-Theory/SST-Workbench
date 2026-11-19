"""Mandatory pinned EulerTrajectoryResolutionGenerator v0.4.0 passive baseline.

No passive-marker diagnostic can promote the finite-core material-vorticity gates.
This is intentionally separate from independent 3D material CPU and GPU lanes.
"""
from __future__ import annotations
import os,subprocess,sys
from pathlib import Path


def run_generator_baseline(scenario,generator,a075,folder,*,confirmed_cost):
    if scenario['pair']!='isolated':
        return {'status':'NOT_COMPARABLE_TO_PAIRED_INITIAL_STATE',
            'message':'Generator v0.4.0 A075 ruban provider initializes an isolated trefoil.'}
    out=Path(folder);out.mkdir(parents=True,exist_ok=False)
    argv=[sys.executable,'-m','resolver.run','--provider','a075',
          '--source',str(Path(a075).resolve()),'--geometry','ruban',
          '--grid',str(scenario['n']),'--time',str(scenario['final_time']),
          '--dt',str(scenario['dt']),'--markers',str(scenario['markers']),
          '--trials','1','--seed','77075','--core',str(scenario['sigma']),
          '--box-length',str(scenario['box_length']), '--output-parent',str(out)]
    if scenario['n']>96:
        if not confirmed_cost:raise RuntimeError('GENERATOR_LARGE_GRID_REQUIRES_CONFIRMED_COST')
        argv.append('--allow-large')
    environment=os.environ.copy()
    environment['PYTHONPATH']=os.pathsep.join([str(Path(generator).resolve()),
                                     str(Path(a075).resolve()),environment.get('PYTHONPATH','')])
    log=out/'generator_baseline.log'
    with log.open('w',encoding='utf8') as w:
        w.write('COMMAND='+repr(argv)+'\n');w.flush()
        p=subprocess.run(argv,cwd=str(Path(generator).resolve()),env=environment,
            stdout=w,stderr=subprocess.STDOUT)
        w.write(f'\nEXIT_STATUS={p.returncode}\n')
    if p.returncode!=0:raise RuntimeError('GENERATOR_V040_BASELINE_EXIT_'+str(p.returncode))
    runs=list(out.rglob('RUN_MANIFEST.json'))
    if len(runs)!=1:raise RuntimeError('GENERATOR_BASELINE_EXPECTS_EXACTLY_ONE_RUN_MANIFEST')
    return {'status':'EXECUTED_PASSIVE_BASELINE_ONLY','version':'v0.4.0',
         'run_manifest':str(runs[0].relative_to(out)),
         'not_material_vorticity_validation':True}
