#!/usr/bin/env python3
"""A080-v0.3.13 projected-vorticity field-line winding gate (CPU diagnostic).

This runs on host NumPy/SciPy after exact Fourier projection; it does NOT launch
Intel Arc or NVIDIA CUDA, nor attest a Framework native worker. Output files
are create-once and include numerical receipt, evidence manifest, report PDF.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json,shutil,sys,traceback,zipfile
from pathlib import Path
from experiment.vorticity_winding_gate import trace_configuration

ROOT=Path(__file__).resolve().parent
VERSION='v0.3.13'
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(p,data):
    path=Path(p)
    if path.exists():raise FileExistsError(path)
    path.write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+'\n','utf-8')

def args_parser(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--N',type=int,default=64)
    p.add_argument('--box',type=float,default=3.2)
    p.add_argument('--core',type=float,default=.12)
    p.add_argument('--samples',type=int,default=512)
    p.add_argument('--n-values',default='0,-3,-2,-1,+1,+2,+3')
    p.add_argument('--chirality',choices=('original','mirror'),default='original')
    p.add_argument('--seed-angles',type=int,default=4)
    p.add_argument('--seed-radii',default='0.45,0.65')
    p.add_argument('--passes',type=int,default=2)
    p.add_argument('--step-fraction',type=float,default=.25)
    p.add_argument('--interp-order',type=int,choices=(1,3),default=3)
    p.add_argument('--max-steps',type=int,default=18000)
    p.add_argument('--allow-expensive',action='store_true')
    p.add_argument('--output-root',type=Path,default=None)
    return p.parse_args(argv)

def make_config(a):
    ns=[int(v.strip()) for v in a.n_values.split(',')]
    radii=[float(v) for v in a.seed_radii.split(',')]
    if a.N>128 and not a.allow_expensive:
        raise ValueError('N>128 needs --allow-expensive due to host RAM and FFT costs')
    if a.N>64 and len(ns)*len(radii)*a.seed_angles*a.passes>32 and not a.allow_expensive:
        raise ValueError('Large N + full seed campaign requires --allow-expensive; reduce --n-values or seeds for pilot')
    return dict(N=a.N,box=a.box,core=a.core,samples=a.samples,chirality=a.chirality,
        n_values=ns,seed_angles=a.seed_angles,seed_radius_fractions=tuple(radii),passes=a.passes,
        step_fraction=a.step_fraction,interp_order=a.interp_order,max_steps=a.max_steps)

def run_gate(cfg):return trace_configuration(**cfg)

def produce(cfg,*,output_root=None):
    utc=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    runname='A080_v0.3.13_PROJECTED_WINDING_'+utc
    parent=Path(output_root) if output_root else ROOT.parent
    parent.mkdir(parents=True,exist_ok=True)
    folder=parent/(runname+'-outputs');folder.mkdir(exist_ok=False)
    save(folder/'CAMPAIGN_CONFIG.json',cfg)
    provenance={'schema':'A080-FIELDLINE-TRACER-PROVENANCE-1',
       'version':VERSION,'actual_computation':'host_numpy_scipy_projected_initial_vorticity',
       'gpu_science_executed':False,'euler_temporal_science_executed':False,
       'framework_runtime_version':'1.1.2','framework_native_worker_attested':False,
       'tracer_source_sha256':sha(ROOT/'experiment/vorticity_winding_gate.py'),
       'model_source_sha256':sha(ROOT/'experiment/euler_twist.py'),
       'launcher_sha256':sha(ROOT/'run_vorticity_winding_gate.py'),
       'status':'DIAGNOSTIC_ONLY'}
    save(folder/'PROVENANCE.json',provenance)
    err=None
    try:
        result=run_gate(cfg)
        save(folder/'VORTICITY_WINDING_GATE.json',result)
    except Exception as e:
        err={'status':'FAILED_OR_BLOCKED','type':type(e).__name__,'error':str(e),
             'traceback':traceback.format_exc()}
        save(folder/'FAILURE.json',err)
        result={'status':'UNRESOLVED_COMPUTATION_FAILURE','fields':[],'scientific_status':'UNRESOLVED'}
    try:
        from fieldline_report import publish_winding_report
        published=publish_winding_report(ROOT,folder,VERSION,runname,provenance,result)
        print('PDF:',parent/published['sidecar'],flush=True)
    except Exception as exc:
        err=err or {'status':'REPORT_PUBLISH_FAILED','error':str(exc)}
        save(folder/'REPORT_PUBLISH_FAILURE.json',{'status':'REPORT_PUBLISH_FAILED','error':str(exc)})
    items=[{'path':f.relative_to(folder).as_posix(),'size':f.stat().st_size,'sha256':sha(f)}
       for f in sorted(folder.rglob('*')) if f.is_file()]
    save(folder/'OUTPUT_MANIFEST.json',{'schema':'A080-WINDING-OUTPUT-MANIFEST-1','status':'DIAGNOSTIC_ONLY',
       'files':items})
    archive=parent/(runname+'-outputs_DIAGNOSTIC.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for file in sorted(folder.rglob('*')):
            if file.is_file():z.write(file,file.relative_to(folder).as_posix())
    (archive.with_suffix(archive.suffix+'.sha256')).write_text(sha(archive)+'  '+archive.name+'\n','ascii')
    print('OUTDIR:',folder,'\nZIP:',archive,flush=True)
    print('WINDING_STATUS:',result['status'],'; science UNRESOLVED',flush=True)
    return 3 if err else 0

def main(argv=None):
    a=args_parser(argv)
    try:return produce(make_config(a),output_root=a.output_root)
    except (ValueError,FileExistsError) as exc:
        print('BLOCKED:',str(exc),file=sys.stderr);return 3
if __name__=='__main__':sys.exit(main())
