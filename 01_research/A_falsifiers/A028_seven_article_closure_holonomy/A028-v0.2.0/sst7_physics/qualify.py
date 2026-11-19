"""Explicit grid/time/core/box/perturbation qualification plan, no fake PASS.
Provider 0.4.0 original kernels remain immutable. Real runs can be expensive.
"""
from __future__ import annotations
import argparse,json,sys
from pathlib import Path
from .external import preflight,run_one,compare_euler_outputs
from .campaign import jsonwrite

def config_ladder(t):
    # Baseline, independent spatial ladder, temporal ladder, core-width and box controls.
    return [
     {'name':'spatial_32','grid':32,'dt':.002,'core_factor':1.,'box_length':10.},
     {'name':'baseline_48','grid':48,'dt':.002,'core_factor':1.,'box_length':10.},
     {'name':'spatial_64','grid':64,'dt':.002,'core_factor':1.,'box_length':10.},
     {'name':'temporal_48_half','grid':48,'dt':.001,'core_factor':1.,'box_length':10.},
     {'name':'core_48_0p8','grid':48,'dt':.002,'core_factor':.8,'box_length':10.},
     {'name':'core_48_1p2','grid':48,'dt':.002,'core_factor':1.2,'box_length':10.},
     {'name':'box_48_12','grid':48,'dt':.002,'core_factor':1.,'box_length':12.},
    ]

def main():
    p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');p.add_argument('--out',default='qualification')
    p.add_argument('--time',type=float,default=.02);p.add_argument('--provider',choices=['a075','a077'],default='a075')
    ns=p.parse_args();out=Path(ns.out);out.mkdir(parents=True,exist_ok=True)
    pre=preflight(need_a077=ns.provider=='a077')
    ladder=config_ladder(ns.time)
    manifest={'status':'NOT_EXECUTED' if not ns.execute else 'STARTED',
              'provider':ns.provider,'uniform_final_time':ns.time,'preflight':pre,
              'ladder':ladder,'results':[],'science_ceiling':'SCREEN_ONLY_NO_MATERIAL_CORE_CERTIFICATION'}
    jsonwrite(out/'PREREG_QUALIFICATION.json',manifest)
    if not ns.execute:
        print('[SST7] Qualification PLAN written; not executed.');return
    if pre['status']!='PREFLIGHT_PATHS_HASHES_OK_NOT_RUNTIME_CERTIFIED':
        print('[SST7] BLOCKED: missing/unpinned official source',file=sys.stderr);sys.exit(3)
    for cfg in ladder:
        entry={'case':cfg,'backend_results':[],'parity':'NOT_EVALUATED'}
        manifest['results'].append(entry)
        base=out/cfg['name']
        for backend in ['python_fp64','intel_xpu_fp32']:
            r=run_one(pre,ns.provider,backend,base/backend,
                grid=cfg['grid'],final_time=ns.time,dt=cfg['dt'],execute=True,
                core_factor=cfg['core_factor'],box_length=cfg['box_length'])
            entry['backend_results'].append(r)
            jsonwrite(out/'QUALIFICATION_RUNNING_LEDGER.json',manifest)
            if r['state']!='EXECUTED':
                manifest['status']='BLOCKED_BACKEND_FAILURE';jsonwrite(out/'QUALIFICATION_FINAL.json',manifest)
                sys.exit(3)
        entry['parity']=compare_euler_outputs(base/'python_fp64',base/'intel_xpu_fp32')
        # Underresolved core widths are diagnostic, not biological/physical passes.
        delta=(10. if cfg['box_length']==10 else cfg['box_length'])/cfg['grid']
        core=.42*cfg['core_factor']
        entry['core_nominal_cells']=core/delta
        entry['core_effective_retained_cells']=(2/3)*core/delta
        entry['core_qualification']='INSUFFICIENT_WIDTH' if entry['core_effective_retained_cells']<4 else 'WIDTH_GATE_ONLY'
        jsonwrite(out/'QUALIFICATION_RUNNING_LEDGER.json',manifest)
    manifest['status']='BACKEND_SCREENING_COMPLETE_PHYSICS_UNRESOLVED'
    jsonwrite(out/'QUALIFICATION_FINAL.json',manifest)
    print(manifest['status'])
if __name__=='__main__':main()
