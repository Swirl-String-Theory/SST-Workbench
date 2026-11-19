"""Framework v1.1.0 scientific backend evidence for A078-v0.2.0.
All implemented backends execute the same FINITE-TIME dynamical model.
Python and C++ share inputs but NOT numerical evolution implementation.
GPU uses independent torch tensor operations on actual XPU/CUDA only.
No emulator, preflight, or C++ compiled-source-only result counts.
"""
from __future__ import annotations
from pathlib import Path
import hashlib,importlib.util,json
import numpy as np
from experiment.ring_model import ring_state,exact_match_pair,evolve
from experiment.torch_gpu import evolve_torch

T_FINAL=.40;DT=.02;NSEG=32;CORE=.16

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def _fingerprint(state,gm,gp):
    h=hashlib.sha256()
    for a in (state,gm,gp):h.update(np.ascontiguousarray(a,dtype='<f8').tobytes())
    h.update(np.asarray([T_FINAL,DT,NSEG,CORE],dtype='<f8').tobytes())
    return h.hexdigest()

def save(output_dir,kind,source_path,root,evidence):
    output_dir=Path(output_dir);output_dir.mkdir(parents=True,exist_ok=True)
    path=output_dir/(kind+'.json')
    path.write_text(json.dumps(evidence,sort_keys=True,indent=2)+'\n',encoding='utf8')
    return {'executed':True,'actual_backend':evidence['actual_backend'],
        'source_path':str(source_path),'source_sha256':sha(root/source_path),
        'evidence_path':str(path.relative_to(output_dir.parent)),
        'evidence_sha256':sha(path),'input_sha256':evidence['input_sha256'],
        'observable':evidence['observable']}

def run_backend_matrix(*,root,cfg,mode,output_dir,devices):
    root=Path(root);out=Path(output_dir)
    x,gm,gp,meta=exact_match_pair(nseg=NSEG,core=CORE)
    fingerprint=_fingerprint(x,gm,gp)
    common={'input_sha256':fingerprint,'executed':True,
            'physical_final_time':T_FINAL,
            'model':'finite-time RK4 of finite-core coaxial rings; reduced model NOT 3D Euler',
            'nseg':NSEG,'core':CORE,'dt':DT,'initial_velocity_match_linf':meta['matching_error_max_abs']}
    a=evolve(x,gm,T_FINAL,DT,NSEG,CORE)
    b=evolve(x,gp,T_FINAL,DT,NSEG,CORE)
    obs=np.concatenate([a[:2].ravel(),b[:2].ravel()]).astype(float).tolist()
    results={'py':save(out,'py',Path('experiment/ring_model.py'),root,
        {**common,'actual_backend':'python','precision':'float64','observable':obs,
         'science_scope':'reduced dynamic ring model'})}
    if devices.get('cpp',{}).get('available',False):
        native=sorted((root/'native_ext').glob('_sst_native*.pyd'))+sorted((root/'native_ext').glob('_sst_native*.so'))
        if native:
            path=native[0];spec=importlib.util.spec_from_file_location('_sst_native',path)
            mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
            if hasattr(mod,'evolve_coaxial'):
                c=mod.evolve_coaxial(x,gm,T_FINAL,DT,NSEG,CORE)
                d=mod.evolve_coaxial(x,gp,T_FINAL,DT,NSEG,CORE)
                results['cpp']=save(out,'cpp',Path('native/cpp/native.cpp'),root,
                    {**common,'actual_backend':'pybind11','precision':'float64',
                     'compiled_binary_sha256':sha(path),
                     'observable':np.concatenate([c[:2].ravel(),d[:2].ravel()]).astype(float).tolist()})
    if devices.get('gpu',{}).get('available',False):
        provider=cfg.get('gpu',{}).get('provider','intel')
        typ='xpu' if provider=='intel' else 'cuda'
        # Let device allocation and synchronization prove real execution; do not
        # fabricate a result if a device allocation/kernel fails.
        dev=typ+':0'
        aa=evolve_torch(x,gm,T_FINAL,DT,NSEG,CORE,device=dev,precision='float32')
        bb=evolve_torch(x,gp,T_FINAL,DT,NSEG,CORE,device=dev,precision='float32')
        results['gpu']=save(out,'gpu',Path('experiment/torch_gpu.py'),root,
            {**common,'actual_backend':'torch_xpu' if provider=='intel' else 'torch_cuda',
             'device_type':typ,'device_name':devices['gpu'].get('device'),
             'precision':'float32','observable':np.concatenate([aa[:2].ravel(),bb[:2].ravel()]).astype(float).tolist()})
    return results
