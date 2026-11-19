"""Framework v1.1.2 hook: REAL Python spectral Euler only; native unimplemented.
DO NOT turn a successful Python experiment into 2-of-3 qualification.
"""
import hashlib
import json
from pathlib import Path
from sst_falsifier import progress
from experiment.euler_twist import execute

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def run_backend_matrix(*,root,cfg,mode,output_dir,devices):
    root=Path(root);out=Path(output_dir)
    records={}
    with progress.phase('BACKEND',completed=0,total=3,backend='py'):
        full=mode.upper() in {'FULL','CERTIFY'}
        config=root/'configs'/('full_protocol.json' if full else 'smoke.json')
        src=root/'experiment'/'euler_twist.py'
        c=json.loads(config.read_text(encoding='utf-8'))
        d=execute(c)
        science=out/'backend_science'
        science.mkdir(parents=True,exist_ok=True)
        obs=[x['fit']['sigma'] for x in d['results']]
        ev={'executed':True,'actual_backend':'python','precision':'float64',
            'physical_final_time':c['t_end'],
            'input_sha256':sha(config),
            'config_source_sha256':sha(config),
            'kernel_source_sha256':sha(src),
            'observable':obs,
            'scientific_qualification':'UNRESOLVED_DIAGNOSTIC_ONLY',
            'Euler_3D_full_field':True,
            'result':d}
        evidence=science/'py.json'
        evidence.write_text(json.dumps(ev,sort_keys=True,indent=2)+'\n',encoding='utf-8')
        records['py']={'executed':True,'actual_backend':'python','precision':'float64',
          'source_path':'experiment/euler_twist.py','source_sha256':sha(src),
          'evidence_path':'backend_science/py.json','evidence_sha256':sha(evidence),
          'input_sha256':sha(config),'observable':obs}
    for idx,kind in ((1,'cpp'),(2,'gpu')):
        with progress.phase('BACKEND',completed=idx,total=3,backend=kind):
            records[kind]={'executed':False,'reason':'NO_INDEPENDENT_3D_EULER_NATIVE_IMPLEMENTATION; FAIL_CLOSED'}
    return records
