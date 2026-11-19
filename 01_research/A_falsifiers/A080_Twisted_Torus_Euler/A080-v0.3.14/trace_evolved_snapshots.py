#!/usr/bin/env python3
"""Hash-verify existing A080-v0.3.14 native GPU snapshots and trace evolved curl.

No CUDA, SYCL, Euler integration or Framework-native science attestation occurs here.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json
from pathlib import Path
from experiment.evolved_vorticity_winding_v0314 import sha256_file,trace_evolved_snapshots

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--snapshot-dir',type=Path,required=True)
    p.add_argument('--config',type=Path,required=True)
    p.add_argument('--interp-order',type=int,choices=(1,3),default=3)
    p.add_argument('--passes',type=int,default=2)
    p.add_argument('--seed-angles',type=int,default=4)
    p.add_argument('--seed-radii',default='0.45,0.65')
    p.add_argument('--step-fraction',type=float,default=.25)
    p.add_argument('--max-steps',type=int,default=18000)
    p.add_argument('--output',type=Path,default=None)
    a=p.parse_args(argv)
    # Preserve original report-ZIP evidence chain. Without the original
    # output manifest and GPU execution receipt, offline retracing must fail.
    evidence_dir=a.manifest.resolve().parent
    output_manifest_path=evidence_dir/'OUTPUT_MANIFEST.json'
    gpu_receipt_path=evidence_dir/'GPU_EXECUTION.json'
    if not output_manifest_path.is_file() or not gpu_receipt_path.is_file():
        raise ValueError('ORIGINAL_EXECUTION_AND_OUTPUT_MANIFEST_REQUIRED')
    output_manifest=json.loads(output_manifest_path.read_text('utf-8'))
    expected={e['path']:e['sha256'] for e in output_manifest['files']}
    for f in (a.manifest,a.config,gpu_receipt_path):
        if f.resolve().parent!=evidence_dir:
            raise ValueError('CONFIG_AND_RECEIPT_MUST_SHARE_ORIGINAL_OUTPUT_FOLDER')
        if expected.get(f.name)!=sha256_file(f):
            raise ValueError('ORIGINAL_OUTPUT_MANIFEST_SHA256_MISMATCH '+f.name)
    gpu=json.loads(gpu_receipt_path.read_text('utf-8'))
    if not (gpu.get('executed') and gpu.get('actual_backend')=='native_cpp_sycl_dd32_research'):
        raise ValueError('ORIGINAL_NATIVE_EULER_GPU_EXECUTION_NOT_ATTESTED_BY_RECEIPT')
    manifest=json.loads(a.manifest.read_text('utf-8'))
    cfg=json.loads(a.config.read_text('utf-8'))
    if manifest.get('schema')!='A080-EVOLVED-VORTICITY-SNAPSHOT-1' or manifest.get('status')!='EXECUTED_NATIVE_GPU_SNAPSHOTS_HASH_VERIFIED':
        raise ValueError('INVALID_OR_UNQUALIFIED_NATIVE_SNAPSHOT_MANIFEST')
    if [x['n'] for x in manifest['entries'] if x['time']==manifest['times'][0]]!=cfg['n_values']:
        raise ValueError('SNAPSHOT_CONFIG_TWIST_MISMATCH')
    if manifest['grid_N']!=cfg['N'] or manifest['box']!=cfg['box']:
        raise ValueError('SNAPSHOT_CONFIG_GRID_OR_BOX_MISMATCH')
    if [x['n'] for x in gpu.get('results',[])]!=cfg['n_values']:
        raise ValueError('GPU_EXECUTION_CASES_MISMATCH')
    for case in gpu['results']:
        from_receipt=[(e['time'],e['file'],e['step']) for e in case.get('snapshots',[])]
        from_manifest=[(e['time'],e['file'],e['step']) for e in manifest['entries'] if e['n']==case['n']]
        if from_receipt!=from_manifest:raise ValueError('NATIVE_GPU_SNAPSHOT_RECEIPT_MISMATCH')
    if manifest['snapshot_directory_name']!=a.snapshot_dir.name:
        raise ValueError('SNAPSHOT_DIRECTORY_IDENTITY_MISMATCH')
    out=a.output or a.manifest.parent/('A080_v0314_EVOLVED_WINDING_RETRACE_'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json')
    if out.exists() or out.with_suffix(out.suffix+'.sha256').exists():raise FileExistsError('REFUSING_OVERWRITE')
    radii=tuple(float(x) for x in a.seed_radii.split(','))
    result=trace_evolved_snapshots(manifest,a.snapshot_dir,cfg,passes=a.passes,seed_angles=a.seed_angles,
      seed_radius_fractions=radii,interp_order=a.interp_order,step_fraction=a.step_fraction,max_steps=a.max_steps)
    out.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n','utf-8')
    out.with_suffix(out.suffix+'.sha256').write_text(sha256_file(out)+'  '+out.name+'\n','ascii')
    print('EXPORTED',out,'status',result['status'],'SCIENTIFIC_STATUS=UNRESOLVED',flush=True)
    return 0 if result['status']=='EVOLVED_EULER_FIELDLINES_DIAGNOSTIC_ONLY' else 2

if __name__=='__main__':raise SystemExit(main())
