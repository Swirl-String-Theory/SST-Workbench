"""Actual static velocity science kernels; independently measured, never mocked.

Execution contract success does NOT qualify the Euler dynamics or E010 source.
"""
from __future__ import annotations
from pathlib import Path
import hashlib, importlib.util,json,sys
import numpy as np
from experiment.filament_dynamics import initial_conditions, velocity_numpy

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save_record(output_dir,kind,source,actual,evidence,root):
    output_dir.mkdir(parents=True,exist_ok=True)
    path=output_dir/f'{kind}.json'
    path.write_text(json.dumps(evidence,sort_keys=True,indent=2)+'\n',encoding='utf8')
    return {'executed':True,'actual_backend':actual,
      'source_path':str(source),'source_sha256':sha(Path(root)/source),
      'evidence_path':str(path.relative_to(output_dir.parent)),
      'evidence_sha256':sha(path),'input_sha256':evidence['input_sha256'],
      'observable':evidence['observable']}

def run_backend_matrix(*,root,cfg,mode,output_dir,devices):
    root=Path(root);out=Path(output_dir);curves,g=initial_conditions(n=32,background=1,deformation=.35)
    core=.14;queries=np.concatenate(curves[:2])[::8].astype(np.float64,copy=True)
    fingerprint=hashlib.sha256()
    for c in curves:fingerprint.update(np.ascontiguousarray(c,dtype='<f8').tobytes())
    fingerprint.update(np.asarray(g+[core],dtype='<f8').tobytes())
    fingerprint.update(queries.astype('<f8').tobytes())
    input_sha=fingerprint.hexdigest()
    # All versions: finite-core, static velocity law only, for backend parity.
    source_py=root/'experiment'/'filament_dynamics.py'
    v=velocity_numpy(curves,g,core,queries).ravel()
    common={'input_sha256':input_sha,'executed':True,'physical_final_time':None,
            'model':'regularized Biot-Savart STATIC kernel; no complete Euler inference'}
    results={'py':save_record(out,'py',source_py.relative_to(root),'python',
          {**common,'actual_backend':'python','precision':'float64','observable':v.tolist()},root)}
    if devices.get('cpp',{}).get('available'):
        source_cpp=root/'native'/'cpp'/'native.cpp'
        modules=list((root/'native_ext').glob('_sst_native*.pyd'))+list((root/'native_ext').glob('_sst_native*.so'))
        if modules:
            from importlib.util import spec_from_file_location, module_from_spec
            native_path=modules[0];spec=spec_from_file_location('_sst_native',native_path)
            mod=module_from_spec(spec);spec.loader.exec_module(mod)
            vv=np.zeros_like(queries)
            for c,circ in zip(curves,g):
                vv+=mod.biot_savart(c,queries,float(circ),float(core))
            results['cpp']=save_record(out,'cpp',source_cpp.relative_to(root),'pybind11',
                {**common,'actual_backend':'pybind11','precision':'float64',
                 'compiled_binary_sha256':sha(native_path), 'observable':vv.ravel().tolist()},root)
    return results
