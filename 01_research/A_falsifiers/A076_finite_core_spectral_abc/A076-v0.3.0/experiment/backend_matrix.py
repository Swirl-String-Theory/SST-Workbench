"""Framework v1.1.0 G10: same pinned A007 Ruban trajectory on independent actual CPUs/GPU.

Not a static ring smoke test. Python NumPy and C++ native execute the *full*
Heun evolution of the Ruban filament closure. GPU uses PyTorch XPU/CUDA.
Failures are NOT_RUN/BLOCKED; no claimed execution without output evidence.
"""
from __future__ import annotations
import hashlib,json
from pathlib import Path
import numpy as np
from experiment.dynamics_engine import load_seed,decimate,evolve_np,evolve_gpu,GAMMA,DELTA,LAMBDA,sha,sha_obj


def run_backend_matrix(*,root,cfg,mode,output_dir,devices):
    from sst_falsifier import progress
    root=Path(root);out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    p,source=load_seed(root)
    full=mode.upper() in ('FULL','CERTIFY')
    n=128 if full else 64
    x=decimate(p,n)
    T=.01 if full else .002;dt=.0005
    payload={'source_sha256':source['seed_sha256'],'n':n,'points':x.tolist(),
      'Gamma':GAMMA,'delta':DELTA,'Lambda':LAMBDA,'final_time':T,'dt':dt,
      'operator':'Ruban midpoint + centered-angle local induction + Heun; paper orientation'}
    input_hash=sha_obj(payload)
    provider=cfg.get('gpu',{}).get('provider','intel')
    records={}
    for i,kind in enumerate(('py','cpp','gpu'),1):
        if not devices.get(kind,{}).get('available'):
            records[kind]={'executed':False,'reason':'BACKEND_PREFLIGHT unavailable'}
            continue
        try:
            with progress.phase('BACKEND',completed=i-1,total=3,backend=kind):
                if kind=='py':
                    result=evolve_np(x,T,dt)
                    src=root/'experiment'/'dynamics_engine.py'
                    actual='python';precision='float64'
                elif kind=='cpp':
                    from native_ext import _sst_native
                    if not hasattr(_sst_native,'ruban_evolve'):
                        raise RuntimeError('Framework native extension lacks A076 v0.3.0 Ruban evolution; rebuild preflight')
                    result=_sst_native.ruban_evolve(x,GAMMA,DELTA,LAMBDA,T,dt)
                    src=root/'native'/'cpp'/'native.cpp'
                    actual='pybind11';precision='float64'
                else:
                    result=evolve_gpu(x,T,dt,provider)
                    src=root/'experiment'/'dynamics_engine.py'
                    actual='torch_xpu' if provider=='intel' else 'torch_cuda';precision='float32'
                arr=np.asarray(result,dtype=np.float64)
                if arr.shape!=(n,3) or not np.isfinite(arr).all():raise ValueError('Invalid final trajectory')
                evidence={'actual_backend':actual,'executed':True,'input_sha256':input_hash,
                    'observable':arr.reshape(-1).tolist(),'precision':precision,'physical_final_time':T,
                    'time_unit':'dimensionless Ruban model time, not SI seconds',
                    'scope':'Ruban 2018 short-time filament closure; not 3-D Euler or knot stability',
                    'source_seed_sha256':source['seed_sha256'],
                    'n':n,'dt':dt,'method':'Heun/RK2','state_hash_sha256':sha_obj(arr.tolist())}
                if kind=='cpp':
                    # Contract's compiled binary is the actual native module invoked above.
                    evidence['compiled_binary_sha256']=devices['cpp']['modules'][0]['sha256']
                if kind=='gpu':evidence['device_type']='xpu' if provider=='intel' else 'cuda'
                target=out/(kind+'.json');target.write_text(json.dumps(evidence,sort_keys=True,indent=2,allow_nan=False)+'\n')
                records[kind]={'actual_backend':actual,'executed':True,
                    'source_path':str(src),'source_sha256':sha(src),
                    'evidence_path':str(target),'evidence_sha256':sha(target),
                    'observable':evidence['observable'],'input_sha256':input_hash}
        except Exception as ex:
            progress.event('BACKEND','ERROR',completed=i,total=3,backend=kind)
            records[kind]={'executed':False,'reason':f'{type(ex).__name__}: {ex}'}
    return records
