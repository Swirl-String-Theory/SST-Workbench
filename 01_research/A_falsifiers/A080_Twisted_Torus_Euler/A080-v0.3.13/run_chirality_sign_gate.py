#!/usr/bin/env python3
"""Run fail-closed A080-v0.3.12 orientation and mirror-parity diagnostics."""
import argparse,hashlib,json,sys
from pathlib import Path
from experiment.chirality_sign_gate import check_chirality_sign

def main(argv=None):
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--N',type=int,default=16)
    a.add_argument('--box',type=float,default=5.)
    a.add_argument('--core',type=float,default=.25)
    a.add_argument('--samples',type=int,default=256)
    a.add_argument('--perturbation-mode',choices=['k1','k2'],default='k1')
    a.add_argument('--with-dynamics',action='store_true')
    a.add_argument('--t-end',type=float,default=.007)
    a.add_argument('--dt-max',type=float,default=.001)
    a.add_argument('--output',type=Path,default=None)
    p=a.parse_args(argv)
    result=check_chirality_sign(N=p.N,box=p.box,core=p.core,samples=p.samples,
        perturbation_mode=p.perturbation_mode,include_dynamics=p.with_dynamics,
        t_end=p.t_end,dt_max=p.dt_max)
    src=Path(__file__).resolve().parent/'experiment/chirality_sign_gate.py'
    result['gate_source_sha256']=hashlib.sha256(src.read_bytes()).hexdigest()
    payload=json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n'
    if p.output:
        p.output.parent.mkdir(parents=True,exist_ok=True)
        if p.output.exists():raise FileExistsError('Existing gate receipt must not be overwritten: '+str(p.output))
        p.output.write_text(payload,'utf-8')
    print(payload)
    return 0 if result['status']=='PASS_SIGN_CONSISTENCY_ONLY' else 3

if __name__=='__main__':sys.exit(main())
