#!/usr/bin/env python3
"""Genuine original Framework v1.1.2 worker Biot--Savart calibration ONLY.

This is NOT the complete A080 Euler/RK4 trajectory operator.  It tests the
user-supplied, hash-pinned native SYCL DD32 or native CUDA FP64 worker on a real
GPU and emits objective calibration evidence without promoting physics gates.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json,math,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--provider',required=True,choices=['intel','cuda'])
    args=p.parse_args(argv)
    source=np.linspace(0,2*math.pi,64,endpoint=False)
    pts=np.column_stack([np.cos(source),np.sin(source),np.zeros_like(source)])
    xs=np.array([[0.,0.,0.],[0.25,0.1,0.2],[0.8,0.,0.15]],dtype=np.float64)
    if args.provider=='intel':
        from sst_falsifier.sycl_worker import biot_savart
        velocity,backend=biot_savart(ROOT,pts,xs,gamma=1.,core=.09,precision='dd32')
    else:
        from sst_falsifier.cuda_dd32 import biot_savart
        velocity,backend=biot_savart(ROOT,pts,xs,gamma=1.,core=.09,precision='float64')
    if not backend.ok:raise RuntimeError('native worker reported failure')
    # Pure CPU numerical comparison to the same smoothed midpoint quadrature.
    nxt=np.roll(pts,-1,axis=0);dl=nxt-pts;mid=(pts+nxt)*0.5
    diff=xs[:,None,:]-mid[None,:,:]
    denom=(np.sum(diff*diff,axis=-1)+0.09**2)**1.5
    cpu=np.sum(np.cross(dl[None,:,:],diff,axis=-1)/(4*math.pi*denom[...,None]),axis=1)
    rel=float(np.linalg.norm(velocity-cpu)/max(np.linalg.norm(cpu),1e-30))
    from dataclasses import asdict
    result={'schema':'A080-NATIVE-WORKER-CALIBRATION-1','provider':args.provider,
            'actual_backend':backend.actual_backend,'precision':backend.precision,
            'device':backend.device_name,'relative_error_to_CPU_FP64_midpoint':rel,
            'native_execution':True,'science_euler_executed':False,'scientific_status':'OPERATOR_CALIBRATION_ONLY',
            'source_sha256':backend.source_sha256,'build_fingerprint_sha256':backend.build_fingerprint_sha256,
            'backend_record':asdict(backend)}
    date=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    outfile=ROOT.parent/f'A080_v0.3.6_{args.provider}_native_worker_calibration_{date}.json'
    outfile.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'output':str(outfile),'scientific_status':result['scientific_status'],
                      'relative_error':rel,'actual_backend':backend.actual_backend},indent=2))
    return 0

if __name__=='__main__':raise SystemExit(main())
