#!/usr/bin/env python3
"""Read-only A080-v0.3.7 actual-time fit audit for TWO GPU output ZIPs.

A temporal comparison requires all physical, geometrical and sampling inputs
except dt_max to match, identical provider/precision, completed n=0 plus cases,
and six actual observations at common physical times. Backend parity requires
same dt_max and allows different providers. No physical PASS is ever produced.
"""
from __future__ import annotations
import argparse
import datetime
import hashlib
import json
import math
import zipfile
from pathlib import Path
from experiment.growth_fit_v037 import fit_growth,compare_on_common_times,CONTRACT,CONTRACT_SHA256,digest

PREFIX='A080_Twisted_Torus_Euler_Growth_v0.3.7'

def sha(b):return hashlib.sha256(b).hexdigest()
def read_run(path):
    path=Path(path)
    if not path.is_file() or path.suffix.lower()!='.zip':raise ValueError('INPUT_NOT_ZIP: '+str(path))
    digest_bytes=sha(path.read_bytes());side=path.with_suffix(path.suffix+'.sha256')
    if side.is_file():
        parts=side.read_text(encoding='utf-8-sig').split()
        if not parts or parts[0].lower()!=digest_bytes:raise ValueError('SOURCE_ARCHIVE_SHA_MISMATCH: '+str(path))
    with zipfile.ZipFile(path,'r') as z:
        required={'CAMPAIGN_CONFIG.json','GPU_EXECUTION.json'}
        if not required.issubset(z.namelist()):raise ValueError('INCOMPLETE_GPU_RUN_ARCHIVE: '+str(path))
        cfg=json.loads(z.read('CAMPAIGN_CONFIG.json'))
        ev=json.loads(z.read('GPU_EXECUTION.json'))
    if not ev.get('executed') or not ev.get('results'):raise ValueError('NOT_EXECUTED_GPU_SCIENCE: '+str(path))
    if ev.get('actual_backend') not in ('torch_cuda_fp64','torch_xpu_dd32_research'):
        raise ValueError('UNSUPPORTED_BACKEND_OR_PRECISION')
    if not math.isclose(float(cfg['t_end']),float(ev['physical_final_time']),abs_tol=1e-13):
        raise ValueError('FINAL_TIME_EVIDENCE_MISMATCH')
    cases={}
    for c in ev['results']:
        n=int(c['n'])
        if n in cases:raise ValueError('DUPLICATE_N_CASE')
        if not math.isclose(float(c['t_end']),float(cfg['t_end']),abs_tol=1e-12):
            raise ValueError('INCOMPLETE_N_CASE')
        fit=fit_growth(c['times'],c['distance'],t_end=cfg['t_end'])
        if fit['status']!='ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID':
            raise ValueError('MISSING_REAL_OBSERVATION_CLOCK: '+str(path)+' n='+str(n)+' '+str(fit['reason']))
        cases[n]={'n':n,'fit_v037':fit,'original_fit':c.get('fit'),'time_steps':int(c['steps']),
                  'source_case_trajectory_sha256':fit['raw_trajectory_sha256']}
    if 0 not in cases:raise ValueError('BASELINE_N0_MISSING')
    for n,r in cases.items():
        r['delta_sigma_v037']=r['fit_v037']['sigma']-cases[0]['fit_v037']['sigma']
    return {'path':str(path),'name':path.name,'archive_sha256':digest_bytes,
            'sidecar_verified':side.is_file(),'provider':ev['provider'],
            'precision':ev['precision'],'backend':ev['actual_backend'],
            'config':cfg,'config_sha256':digest(cfg),'cases':cases,
            'version':ev.get('version','NOT_RECORDED'),
            'original_scientific_status':ev.get('scientific_status')}

def compare(a,b,mode='temporal'):
    if mode not in ('temporal','backend'):raise ValueError('MODE_NOT_SUPPORTED')
    ca=dict(a['config']);cb=dict(b['config'])
    da=ca.pop('dt_max');db=cb.pop('dt_max')
    if ca!=cb:raise ValueError('PHYSICAL_CONFIG_OR_SEED_MISMATCH')
    if set(a['cases'])!=set(b['cases']):raise ValueError('TWIST_SET_MISMATCH')
    if mode=='temporal':
        if a['backend']!=b['backend']:raise ValueError('TEMPORAL_BACKEND_MISMATCH')
        if math.isclose(float(da),float(db),rel_tol=1e-12):raise ValueError('TIME_STEPS_NOT_REFINED')
    else:
        if not math.isclose(float(da),float(db),rel_tol=1e-12):raise ValueError('BACKEND_DT_MISMATCH')
        if a['backend']==b['backend']:raise ValueError('TWO_DISTINCT_BACKENDS_REQUIRED')
    rows=[]
    for n in sorted(a['cases']):
        x=a['cases'][n];y=b['cases'][n]
        audit=compare_on_common_times(x['fit_v037'],y['fit_v037'])
        rows.append({'n':n,'sigma_a':x['fit_v037']['sigma'],'sigma_b':y['fit_v037']['sigma'],
                     'delta_sigma_a':x['delta_sigma_v037'],'delta_sigma_b':y['delta_sigma_v037'],
                     'sigma_difference':audit['sigma_difference'],
                     'delta_sigma_difference':x['delta_sigma_v037']-y['delta_sigma_v037'],
                     'actual_time_indices_a':x['fit_v037']['raw_sample_indices'],
                     'actual_time_indices_b':y['fit_v037']['raw_sample_indices'],
                     'fit_evidence_sha256':audit['source_receipts'],
                     'observation_clock':audit['time_grid']})
    return {'schema':'A080-V037-PAIRWISE-OBSERVATION-AUDIT-1','version':'v0.3.7',
            'mode':mode,'status':'COMMON_REAL_OBSERVATION_CLOCK_DIAGNOSTIC_VALID',
            'physical_science_status':'UNRESOLVED','new_euler_execution':False,
            'source_a':{'name':a['name'],'sha256':a['archive_sha256'],'backend':a['backend'],'dt_max':da},
            'source_b':{'name':b['name'],'sha256':b['archive_sha256'],'backend':b['backend'],'dt_max':db},
            'physical_config_except_dt_max_sha256':digest(ca),
            'observation_contract':CONTRACT,'observation_contract_sha256':CONTRACT_SHA256,
            'note':'Historical runs: posthoc actual-time re-fit; v0.3.7 step partition is different and was not executed. No physics or generator-certification claim.',
            'rows':rows}

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--run-a',required=True,type=Path)
    ap.add_argument('--run-b',required=True,type=Path)
    ap.add_argument('--mode',choices=('temporal','backend'),default='temporal')
    ap.add_argument('--output-parent',type=Path,default=Path(__file__).resolve().parent.parent)
    args=ap.parse_args(argv)
    result=compare(read_run(args.run_a),read_run(args.run_b),mode=args.mode)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    dest=args.output_parent/(PREFIX+'-observation_audit_'+stamp+'-outputs')
    dest.mkdir(parents=True,exist_ok=False)
    (dest/'OBSERVATION_COMPARISON.json').write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')
    archive=Path(str(dest)+'.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.write(dest/'OBSERVATION_COMPARISON.json','OBSERVATION_COMPARISON.json')
    digest_archive=sha(archive.read_bytes())
    (Path(str(archive)+'.sha256')).write_text(digest_archive+'  '+archive.name+'\n')
    print(json.dumps({'status':result['status'],'mode':args.mode,'new_euler_execution':False,
                      'output_dir':str(dest),'zip':str(archive),
                      'sha256':digest_archive,'physical_status':'UNRESOLVED'},indent=2))
    return 0
if __name__=='__main__':raise SystemExit(main())
