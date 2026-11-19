"""Create-only diagnostic Euler campaign runner (not framework CERTIFY).

Outputs are not physics PASS, never overwrite existing archives, preserve provenance.
"""
from __future__ import annotations
import argparse,hashlib,json,datetime,zipfile,os,sys
from pathlib import Path
from experiment.euler_cpp import execute

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--config',default='configs/smoke.json')
    ap.add_argument('--label',default='smoke')
    ap.add_argument('--output-parent',default='.')
    a=ap.parse_args()
    root=Path(__file__).resolve().parent
    conf=Path(a.config)
    if not conf.is_absolute(): conf=root/conf
    cfg=json.loads(conf.read_text(encoding='utf-8'))
    timestamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    label=''.join(c for c in a.label if c.isalnum() or c in '-_')[:50]
    prefix='A080_Twisted_Torus_Euler_Growth_v0.3.2'
    parent=Path(a.output_parent).resolve();parent.mkdir(parents=True,exist_ok=True)
    out=parent/(f'{prefix}_{label}_{timestamp}-outputs')
    out.mkdir(exist_ok=False)
    data=execute(cfg,case_dir=out/'cpp_cases')
    p=out/'RAW_EULER_RESULTS.json';p.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    receipt={'schema':'A080-SCIENCE-RUN-1','science_status':'UNRESOLVED_DIAGNOSTIC_ONLY',
       'config_file_sha256':sha(conf),'euler_solver_source_sha256':sha(root/'native/cpp/native.cpp'),
       'runner_source_sha256':sha(__file__),'config':cfg,'measured_discovery':data['discovery'],
       'scoping':{'framework_certify':False,'independent_backend':False,'spatial_convergence':False,'temporal_convergence':False}}
    (out/'RUN_RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    (out/'README.txt').write_text('DEVELOPMENT DIAGNOSTIC ONLY. This result is not qualified as Euler knot stability.\n')
    man={'files':{f.name:sha(f) for f in sorted(out.iterdir()) if f.is_file()}}
    (out/'FILE_MANIFEST.json').write_text(json.dumps(man,indent=2,sort_keys=True)+'\n')
    zipfile_path=parent/(out.name+'.zip')
    with zipfile.ZipFile(zipfile_path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(out.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(parent))
    sidecar=zipfile_path.with_suffix(zipfile_path.suffix+'.sha256')
    sidecar.write_text(f'{sha(zipfile_path)}  {zipfile_path.name}\n')
    print(json.dumps({'science_status':'UNRESOLVED_DIAGNOSTIC_ONLY',
                      'output':str(out),'archive':str(zipfile_path),
                      'best_n_diagnostic':data['discovery']['best_n_diagnostic']},indent=2))

if __name__=='__main__':main()
